"""Atomic athlete settings, reports and staff decisions. No transport-specific permissions."""

from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from . import member_policy as policy
from . import service, staff
from .models import Account, Session, StaffAudit, StaffMember, ViolationReport
from .staff_policy import permits


def _check_session(current, owner):
    if owner.status != "active" or not Session.objects.select_for_update().filter(
        pk=current.pk, account=owner, revoked_at__isnull=True, expires_at__gt=timezone.now(),
    ).exists():
        raise PermissionError


@transaction.atomic
def update_preferences(current, revision, display_name, options):
    values = policy.preferences(revision, display_name, options)
    owner = Account.objects.select_for_update().get(pk=current.account_id)
    _check_session(current, owner)
    if revision != owner.settings_revision:
        if revision + 1 == owner.settings_revision and all(getattr(owner, k) == v for k, v in values.items()):
            return owner
        raise staff.Conflict
    for name, value in values.items():
        setattr(owner, name, value)
    owner.settings_revision += 1
    owner.save(update_fields=[*values, "settings_revision"])
    return owner


@transaction.atomic
def submit(current, public_code, key, category, description):
    if category not in policy.CATEGORIES:
        raise ValueError
    description = policy.clean_text(description, 5, 500)
    # Both accounts in one order so reciprocal reports and suspension cannot interleave.
    accounts = list(Account.objects.select_for_update().filter(
        Q(pk=current.account_id) | Q(public_code=public_code)
    ).order_by("pk"))
    owner = next(a for a in accounts if a.pk == current.account_id)
    _check_session(current, owner)
    target = next((a for a in accounts if a.pk != owner.pk), None)
    if not target:
        raise ValueError
    prior = ViolationReport.objects.filter(reporter=owner, idempotency_key=key).first()
    if prior:
        if (prior.subject_id, prior.category, prior.description) != (target.pk, category, description):
            raise staff.Conflict
        return prior
    if target.status == "closed":
        raise ValueError
    if ViolationReport.objects.filter(reporter=owner, subject=target, status="open").exists():
        raise staff.Conflict
    service._take(service._digest("report", str(owner.pk)), 10, timedelta(hours=1))
    return ViolationReport.objects.create(
        reporter=owner, subject=target, category=category, description=description, idempotency_key=key,
    )


def _operator(current, permission):
    actor = StaffMember.objects.select_for_update().get(pk=current.member_id)
    if not permits(actor.role, actor.scope, permission) or not staff.active().select_for_update().filter(
            pk=current.pk).exists():
        raise PermissionError
    return actor


def _prior(actor, action, key, target_id, status, reason, revision=None):
    event = StaffAudit.objects.filter(
        actor=actor, idempotency_key=key, action__in=("account.status", "report.resolve"),
    ).first()
    if event and (event.target_id != target_id or event.action != action or event.reason != reason
                  or event.after["status"] != status or event.before.get("revision") != revision):
        raise staff.Conflict
    return event


@transaction.atomic
def set_status(current, account_id, request_id, key, status, reason, revision):
    actor = _operator(current, "user.suspend")
    reason = policy.decision(status, reason, account=True)
    if not policy.valid_revision(revision) or revision == 0:
        raise ValueError
    previous = _prior(actor, "account.status", key, account_id, status, reason, revision)
    if previous:
        return previous
    target = Account.objects.select_for_update().get(pk=account_id)
    if target.status_revision != revision or not policy.transition_allowed(target.status, status):
        raise staff.Conflict
    before = {"status": target.status, "revision": revision}
    target.status, target.status_revision, target.status_changed_at = status, revision + 1, timezone.now()
    target.save(update_fields=["status", "status_revision", "status_changed_at"])
    # Reactivation must never bring back an old session, even for a pre-migration suspension.
    Session.objects.filter(account=target, revoked_at__isnull=True).update(revoked_at=target.status_changed_at)
    return staff.record(actor, "account.status", target, request_id, reason, before,
                        {"status": status, "revision": revision + 1}, key=key, target_type="account")


@transaction.atomic
def resolve(current, report_id, request_id, key, status, reason):
    actor = _operator(current, "report.resolve")
    reason = policy.decision(status, reason)
    previous = _prior(actor, "report.resolve", key, report_id, status, reason)
    if previous:
        return previous
    report = ViolationReport.objects.select_for_update().get(pk=report_id)
    if report.status != "open":
        raise staff.Conflict
    report.status, report.resolved_at, report.resolved_by, report.reason = status, timezone.now(), actor, reason
    report.save(update_fields=["status", "resolved_by", "resolved_at", "reason"])
    return staff.record(actor, "report.resolve", report, request_id, reason, {"status": "open"},
                        {"status": status}, key=key, target_type="report")
