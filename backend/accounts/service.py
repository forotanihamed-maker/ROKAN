"""One-time codes and opaque sessions. No delivery side effect holds a database lock."""

from datetime import timedelta
from math import ceil
import re
import secrets
from uuid import uuid4

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from . import delivery
from .models import Account, Challenge, RateWindow, Session
from .policy import ATTEMPTS, CODE_LIFETIME, RESEND_AFTER, SESSION_LIFETIME, SESSION_LIMIT, peer_address


SUSPENDED = object()


class Limited(Exception):
    def __init__(self, wait):
        self.seconds = max(1, ceil(wait.total_seconds()))


class Exhausted(Limited):
    """A spent challenge cannot be retried even after the resend delay."""


def _digest(scope, value):
    return salted_hmac(f"rokan.auth.v1.{scope}", value, secret=settings.AUTH_SECRET, algorithm="sha256").hexdigest()


def _take(key, limit, period):
    # The unique key also serializes concurrent first use. Call under transaction.atomic.
    window, _ = RateWindow.objects.select_for_update().get_or_create(
        key=key, defaults={"started_at": timezone.now},
    )
    now = timezone.now()
    remaining = window.started_at + period - now
    if remaining <= timedelta(0):
        window.started_at, window.count = now, 0
    elif window.count >= limit:
        raise Limited(remaining)
    window.count += 1
    window.save(update_fields=["started_at", "count"])


@transaction.atomic
def _reserve(phone_key, purpose):
    _take(phone_key, 5, timedelta(hours=1))
    row = Challenge.objects.select_for_update().filter(pk=phone_key).first()
    now = timezone.now()
    if row and row.issued_at + RESEND_AFTER > now:
        raise Limited(row.issued_at + RESEND_AFTER - now)

    challenge_id = uuid4()
    code = f"{secrets.randbelow(1_000_000):06d}"
    challenge = Challenge(
        phone_key=phone_key, challenge_id=challenge_id, purpose=purpose, issued_at=now,
        expires_at=now + CODE_LIFETIME, code_digest=_digest("code", f"{challenge_id}:{code}"),
    )
    challenge.save(force_insert=row is None, force_update=row is not None)
    return challenge, code


def issue(phone, purpose, peer):
    with transaction.atomic():
        _take(_digest("send-ip", str(peer)), 20, timedelta(minutes=10))
    if not delivery.allowed(phone):
        raise delivery.Unavailable
    return send_code(phone, _digest("phone", phone), purpose)


def send_code(phone, key, purpose):
    challenge, code = _reserve(key, purpose)
    delivery.deliver(phone, challenge.challenge_id, code)
    # A timeout, crash or superseding send must never enable an unconfirmed delivery.
    now = timezone.now()
    updated = Challenge.objects.filter(
        challenge_id=challenge.challenge_id, expires_at__gt=now, delivered_at__isnull=True,
    ).update(delivered_at=now)
    if not updated:
        raise delivery.Unavailable
    return challenge


def _open_session(account, client, now, recovery):
    active = Session.objects.filter(account=account, revoked_at__isnull=True, expires_at__gt=now)
    if recovery:
        active.update(revoked_at=now)
    else:
        keep = list(active.order_by("-created_at", "-id").values_list("pk", flat=True)[:SESSION_LIMIT - 1])
        active.exclude(pk__in=keep).update(revoked_at=now)
    token = secrets.token_urlsafe(32)
    session = Session.objects.create(
        account=account, client=client, token_digest=_digest("session", token),
        created_at=now, expires_at=now + SESSION_LIFETIME,
    )
    return session, token


@transaction.atomic
def verify(phone, challenge_id, code, client, peer):
    _take(_digest("verify-ip", str(peer)), 30, timedelta(minutes=1))
    challenge = consume_code(_digest("phone", phone), challenge_id, code)
    if not challenge:
        return None
    account = Account.objects.select_for_update().filter(phone=phone).first()
    if challenge.purpose == "register":
        if account:
            return None
        account = Account.objects.create(phone=phone)
    if account and account.status == "suspended":
        # Return after consuming the proof. A failed verification must not disclose account status.
        return SUSPENDED
    if (not account or account.status != "active" or
            (account.status_changed_at and challenge.issued_at <= account.status_changed_at)):
        return None
    return _open_session(account, client, timezone.now(), challenge.purpose == "recovery")


def consume_code(key, challenge_id, code):
    """Lock and consume one code in the caller's session-creation transaction."""
    challenge = Challenge.objects.select_for_update().filter(
        pk=key, challenge_id=challenge_id,
    ).first()
    now = timezone.now()
    if (not challenge or not challenge.delivered_at or challenge.consumed_at
            or challenge.expires_at <= now):
        return None
    if challenge.attempts >= ATTEMPTS:
        raise Exhausted(challenge.issued_at + RESEND_AFTER - now)
    if not constant_time_compare(challenge.code_digest, _digest("code", f"{challenge_id}:{code}")):
        challenge.attempts += 1
        challenge.save(update_fields=["attempts"])
        return None

    # Consume even if the selected flow is unavailable. Never create an account on recovery.
    challenge.consumed_at = now
    challenge.code_digest = ""
    challenge.save(update_fields=["consumed_at", "code_digest"])
    return challenge


def bearer_digest(request, scope):
    """Only a live bearer capability can establish an account, never an identity header."""
    try:
        if settings.OTP_CHANNEL != "local" or not peer_address(request.META.get("REMOTE_ADDR")).is_loopback:
            return None
    except ValueError:
        return None
    raw = request.headers.get("Authorization", "")
    match = re.fullmatch(r"Bearer ([a-zA-Z0-9_-]{43})", raw)
    return _digest(scope, match[1]) if match else None


def authenticated(request):
    digest = bearer_digest(request, "session")
    if not digest:
        return None
    return Session.objects.select_related("account").filter(
        token_digest=digest, account__status="active",
        revoked_at__isnull=True, expires_at__gt=timezone.now(),
    ).first()


def sessions_for(current):
    return Session.objects.filter(
        account_id=current.account_id, revoked_at__isnull=True, expires_at__gt=timezone.now(),
    ).order_by("-created_at", "-id")[:SESSION_LIMIT]


def revoke(current, target):
    scoped = Session.objects.filter(pk=target, account_id=current.account_id)
    return bool(scoped.filter(revoked_at__isnull=True).update(revoked_at=timezone.now()) or scoped.exists())
