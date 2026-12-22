"""Independent staff credentials and sessions. The SMS transport is shared with athletes."""

from datetime import timedelta
import secrets
from uuid import uuid4

from django.contrib.auth.hashers import check_password, make_password
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from . import delivery, service
from .models import StaffAudit, StaffCredential, StaffMember, StaffSession
from .staff_policy import SESSION_LIFETIME, can_change, valid_grant, valid_reason


class Conflict(Exception):
    pass


def grant(member):
    return {"role": member.role, "scope": member.scope, "revision": member.revision}


def record(actor, action, member, request_id, reason, before, after, *, key=None, target_type="staff"):
    return StaffAudit.objects.create(
        actor=actor, action=action, target_type=target_type, target_id=member.pk,
        request_id=request_id, idempotency_key=key or uuid4(), reason=reason, before=before, after=after,
    )


def invalidate(member):
    StaffSession.objects.filter(member=member, revoked_at__isnull=True).update(revoked_at=timezone.now())


@transaction.atomic
def provision(phone, password, name, role, scope, *, reset=False):
    """Called only by the local operator using the owner connection, never over HTTP."""
    if not delivery.allowed(phone) or not 12 <= len(password) <= 128 or not password.strip():
        raise ValueError
    member = StaffMember.objects.select_for_update().filter(phone=phone).first()
    if reset:
        if not member:
            raise ValueError
        previous = grant(member)
        member.revision += 1
        member.save(update_fields=["revision"])
        invalidate(member)
    else:
        if member or not valid_grant(role, scope) or not 1 <= len(name.strip()) <= 80:
            raise ValueError
        previous = None
        member = StaffMember.objects.create(phone=phone, display_name=name.strip(), role=role, scope=scope)
    StaffCredential.objects.update_or_create(member=member, defaults={"password_hash": make_password(password)})
    record(None, "staff.reset" if reset else "staff.provision", member, uuid4(),
           "بازنشانی دسترسی در ترمینال محلی" if reset else "ایجاد حساب در ترمینال محلی", previous, grant(member))
    return member


def challenge_key(member):
    return service._digest("staff-otp", f"{member.pk}:{member.revision}")


def issue(phone, password, peer):
    with transaction.atomic():
        service._take(service._digest("staff-ip", str(peer)), 30, timedelta(minutes=10))
        service._take(service._digest("staff-password", phone), 6, timedelta(minutes=10))
    credential = StaffCredential.objects.select_related("member").filter(member__phone=phone).first()
    # Django also runs a password hash for an unknown account.
    if not check_password(password, credential.password_hash if credential else None):
        return None
    if not credential or credential.member.role == "disabled" or not delivery.allowed(phone):
        return None
    return service.send_code(phone, challenge_key(credential.member), "login")


@transaction.atomic
def verify(phone, challenge_id, code, peer, request_id):
    service._take(service._digest("staff-verify", str(peer)), 30, timedelta(minutes=1))
    member = StaffMember.objects.select_for_update().filter(phone=phone).exclude(role="disabled").first()
    if not member or not service.consume_code(challenge_key(member), challenge_id, code):
        return None
    invalidate(member)
    token = secrets.token_urlsafe(32)
    now = timezone.now()
    session = StaffSession.objects.create(
        member=member, revision=member.revision, token_digest=service._digest("staff-session", token),
        created_at=now, expires_at=now + SESSION_LIFETIME,
    )
    record(member, "staff.login", member, request_id, "ورود دومرحله‌ای", None, {"active": True})
    return session, token


def active():
    return StaffSession.objects.filter(
        revoked_at__isnull=True, expires_at__gt=timezone.now(), revision=F("member__revision"),
    ).exclude(member__role="disabled")


def authenticated(request):
    digest = service.bearer_digest(request, "staff-session")
    return active().select_related("member").filter(token_digest=digest).first() if digest else None


@transaction.atomic
def logout(current, request_id):
    if StaffSession.objects.filter(pk=current.pk, revoked_at__isnull=True).update(revoked_at=timezone.now()):
        record(current.member, "staff.logout", current.member, request_id,
               "خروج از پنل", {"active": True}, {"active": False})


@transaction.atomic
def change(current, target_id, request_id, key, *, action, revision, role, scope, reason):
    if (action not in ("change", "revoke") or type(revision) is not int or not 1 <= revision < 2147483647
            or not valid_grant(role, scope) or role == "system" or not valid_reason(reason)):
        raise ValueError
    reason = reason.strip()
    # Lock both accounts in one consistent order. Re-read grants after waiting.
    people = {m.pk: m for m in StaffMember.objects.select_for_update().filter(
        pk__in=[current.member_id, target_id]).order_by("pk")}
    actor, target = people.get(current.member_id), people.get(target_id)
    if not actor or not target or not can_change(actor, target) or not active().filter(pk=current.pk).exists():
        raise PermissionError
    event = "staff." + action
    previous = StaffAudit.objects.filter(
        actor=actor, idempotency_key=key, action__in=("staff.change", "staff.revoke"),
    ).first()
    if previous:
        if (previous.target_id != target.pk or previous.action != event or previous.reason != reason
                or previous.before["revision"] != revision or previous.after["role"] != role
                or previous.after["scope"] != scope):
            raise Conflict
        return previous
    if target.revision != revision:
        raise Conflict
    unchanged = (target.role, target.scope) == (role, scope)
    if (action == "revoke") != unchanged:
        raise ValueError
    before = grant(target)
    target.role, target.scope = role, scope
    target.revision += 1
    target.save(update_fields=["role", "scope", "revision"])
    invalidate(target)
    return record(actor, event, target, request_id, reason, before, grant(target), key=key)
