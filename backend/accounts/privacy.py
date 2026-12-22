"""Per-account consent and irreversible account closure. No stored preference grants a media right."""

from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from vault import retention
from vault.models import PrivateFile
from . import service, staff
from .member_policy import PREFERENCES, valid_revision
from .members import _check_session
from .models import Account, Challenge, FitnessProfile, PrivacyDecision, Session, ViolationReport

POLICY = 1
CHOICES = ("camera", "storage", "upload", "reuse")


def latest(account_id):
    return PrivacyDecision.objects.filter(account_id=account_id).order_by("-revision").first()


def options(row):
    return {key: bool(row and row.policy == POLICY and not row.closed and getattr(row, key)) for key in CHOICES}


def permits(choices, operation):
    required = {
        "camera": ("camera",), "storage": ("storage",),
        "upload": ("storage", "upload"), "reuse": ("storage", "upload", "reuse"),
    }
    return operation in required and all(choices.get(k) is True for k in required[operation])


def allowed(account_id, operation, revision):
    """Check again at each processing boundary. Never resume stale work after a re-grant."""
    row = latest(account_id)
    return bool(row and row.revision == revision and permits(options(row), operation)
                and Account.objects.filter(pk=account_id, status="active").exists())


def _guard(event):
    # The offline restore harness has its own persistent, append-only list outside the archive.
    # A missing marker directory aborts the transaction. An orphan marker fails restore closed.
    if settings.RESTORE_GUARD:
        directory = Path(settings.RESTORE_GUARD)
        if not (directory / "ready").is_file():
            raise OSError
        try:
            (directory / event.pk.hex).touch(exist_ok=False)
        except PermissionError as exc:
            # Keep filesystem denial distinct from an expired athlete session.
            raise OSError("Restore guard unavailable") from exc


@transaction.atomic
def decide(current, revision, policy, choice, enabled):
    if (not valid_revision(revision) or type(policy) is not int or policy != POLICY
            or choice not in CHOICES or type(enabled) is not bool):
        raise ValueError
    owner = Account.objects.select_for_update().get(pk=current.account_id)
    _check_session(current, owner)
    previous = latest(owner.pk)
    values = options(previous)
    if revision != (previous.revision if previous else 0):
        if previous and previous.revision == revision + 1 and previous.policy == POLICY:
            before = options(PrivacyDecision.objects.filter(account=owner, revision=revision).first())
            if values == {**before, choice: enabled} and before[choice] != enabled:
                return previous
        raise staff.Conflict
    if previous and previous.policy == POLICY and values[choice] == enabled:
        return previous
    # A grant cannot make files that predate the required pair of permissions readable.
    had_upload = permits(values, "upload")
    values[choice] = enabled
    event = PrivacyDecision.objects.create(account=owner, revision=revision + 1, policy=POLICY, **values)
    if choice in ("upload", "storage") and (not enabled or not had_upload):
        retention.revoke(owner.pk)
    if not enabled:
        _guard(event)
    return event


def close_key(current):
    # A deletion proof is bound to the initiating live session and cannot be a login code.
    return service._digest("delete", f"{current.account_id}:{current.pk}")


@transaction.atomic
def close(current, challenge_id, code):
    if not service.consume_code(close_key(current), challenge_id, code):
        return None
    # Match the ordinary OTP lock order. Invalidate any outstanding pre-closure login first.
    now = timezone.now()
    challenge = Challenge.objects.select_for_update().filter(
        pk=service._digest("phone", current.account.phone), consumed_at__isnull=True,
    ).first()
    if challenge:
        # Even a still-undelivered attempt must be invalidated before a new account can use this number.
        challenge.challenge_id, challenge.code_digest = uuid4(), ""
        challenge.save(update_fields=["challenge_id", "code_digest"])
    owner = Account.objects.select_for_update().get(pk=current.account_id)
    _check_session(current, owner)
    previous = latest(owner.pk)
    event = PrivacyDecision.objects.create(
        account=owner, policy=POLICY, revision=(previous.revision if previous else 0) + 1,
        closed=True, **options(None),
    )
    retention.revoke(owner.pk)
    Session.objects.filter(account=owner, revoked_at__isnull=True).update(revoked_at=now)
    FitnessProfile.objects.filter(account=owner).delete()
    cases = ViolationReport.objects.filter(Q(reporter=owner) | Q(subject=owner))
    cases.update(description="متن گزارش به دلیل حذف حساب پاک شد.")
    cases.exclude(status="open").update(reason="متن تصمیم حذف شد.")
    Account.objects.filter(pk=owner.pk).update(
        phone=None, public_code=uuid4(), display_name="حساب حذف‌شده", status="closed",
        status_revision=owner.status_revision + 1, status_changed_at=now,
        settings_revision=owner.settings_revision + 1, **dict.fromkeys(PREFERENCES, False),
    )
    _guard(event)
    return event


def receipt(event):
    return {"id": event.pk, "closed_at": event.recorded_at,
            "pending_files": PrivateFile.objects.filter(owner_id=event.account_id, purged_at__isnull=True).count()}
