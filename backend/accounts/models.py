from uuid import uuid4

from django.contrib.postgres.functions import RandomUUID
from django.db import models

from .member_policy import CATEGORIES, DECISIONS
from .policy import ATTEMPTS, CLIENTS, PURPOSES
from .fitness import EQUIPMENT, GOALS, LEVELS, LOCATIONS, PHOTO_BYTES
from .staff_policy import ROLES, SCOPED_ROLES, SPORTS


class Account(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    phone = models.CharField(max_length=11, unique=True, null=True)
    display_name = models.CharField(max_length=80, default="ورزشکار")
    status = models.CharField(max_length=12, default="active")
    created_at = models.DateTimeField(auto_now_add=True)
    public_code = models.UUIDField(unique=True, editable=False, db_default=RandomUUID())
    status_revision = models.PositiveIntegerField(db_default=1)
    status_changed_at = models.DateTimeField(null=True)
    settings_revision = models.PositiveIntegerField(db_default=0)
    show_name = models.BooleanField(db_default=False)
    allow_invites = models.BooleanField(db_default=False)
    motivation = models.BooleanField(db_default=False)
    training = models.BooleanField(db_default=False)
    challenges = models.BooleanField(db_default=False)
    results = models.BooleanField(db_default=False)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(status_revision__gt=0), name="account_status_revision"),
            models.CheckConstraint(condition=models.Q(phone__isnull=False) | models.Q(status="closed"),
                                   name="account_live_phone"),
            models.CheckConstraint(condition=models.Q(phone__regex=r"^09[0-9]{9}$"), name="account_mobile"),
            models.CheckConstraint(condition=models.Q(status__in=("active", "suspended", "closed")),
                                   name="account_valid_status"),
        ]


class PrivacyDecision(models.Model):
    """Immutable consent snapshots. A missing decision authorizes nothing."""
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    account = models.ForeignKey(Account, on_delete=models.PROTECT)
    revision = models.PositiveIntegerField()
    policy = models.PositiveSmallIntegerField()
    recorded_at = models.DateTimeField(auto_now_add=True)
    camera = models.BooleanField()
    storage = models.BooleanField()
    upload = models.BooleanField()
    reuse = models.BooleanField()
    closed = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["account", "revision"], name="consent_revision"),
            models.UniqueConstraint(fields=["account"], condition=models.Q(closed=True), name="consent_closed_once"),
            models.CheckConstraint(condition=models.Q(revision__gt=0, policy__gt=0), name="consent_positive"),
            models.CheckConstraint(condition=models.Q(closed=False) | models.Q(
                camera=False, storage=False, upload=False, reuse=False), name="consent_closed_off"),
        ]


class FitnessProfile(models.Model):
    account = models.OneToOneField(Account, primary_key=True, on_delete=models.CASCADE)
    revision = models.PositiveIntegerField()
    age = models.PositiveSmallIntegerField()
    height_cm = models.PositiveSmallIntegerField()
    weight_kg = models.DecimalField(max_digits=4, decimal_places=1)
    goal = models.CharField(max_length=16)
    level = models.CharField(max_length=16)
    experience_months = models.PositiveSmallIntegerField()
    days = models.PositiveSmallIntegerField()
    location = models.CharField(max_length=16)
    equipment = models.PositiveSmallIntegerField()
    photo = models.BinaryField(null=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(revision__gt=0), name="fitness_revision"),
            models.CheckConstraint(condition=models.Q(age__range=(1, 120)), name="fitness_age"),
            models.CheckConstraint(condition=models.Q(height_cm__range=(50, 250)), name="fitness_height"),
            models.CheckConstraint(condition=models.Q(weight_kg__range=(10, 400)), name="fitness_weight"),
            models.CheckConstraint(condition=models.Q(goal__in=GOALS), name="fitness_goal"),
            models.CheckConstraint(condition=models.Q(level__in=LEVELS), name="fitness_level"),
            models.CheckConstraint(condition=models.Q(location__in=LOCATIONS), name="fitness_location"),
            models.CheckConstraint(condition=models.Q(experience_months__lte=models.F("age") * 12),
                                   name="fitness_experience"),
            models.CheckConstraint(condition=models.Q(days__range=(1, 127)), name="fitness_days"),
            models.CheckConstraint(condition=models.Q(equipment__lt=2 ** len(EQUIPMENT)), name="fitness_equipment"),
            models.CheckConstraint(condition=models.Q(photo__isnull=True) | models.Q(
                models.lookups.Exact(models.Func("photo", function="octet_length",
                                                 output_field=models.IntegerField()), PHOTO_BYTES)
            ), name="fitness_photo_size"),
        ]


class Challenge(models.Model):
    # A new request replaces the only slot for this phone, across all purposes.
    phone_key = models.CharField(max_length=64, primary_key=True)
    challenge_id = models.UUIDField(unique=True, default=uuid4)
    purpose = models.CharField(max_length=12)
    code_digest = models.CharField(max_length=64)
    attempts = models.PositiveSmallIntegerField(default=0)
    issued_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    delivered_at = models.DateTimeField(null=True)
    consumed_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(purpose__in=PURPOSES), name="challenge_purpose"),
            models.CheckConstraint(condition=models.Q(attempts__lte=ATTEMPTS), name="challenge_attempts"),
            models.CheckConstraint(condition=models.Q(expires_at__gt=models.F("issued_at")), name="challenge_ttl"),
            models.CheckConstraint(
                condition=models.Q(consumed_at__isnull=True) | models.Q(delivered_at__isnull=False),
                name="challenge_delivered_before_use",
            ),
        ]


class RateWindow(models.Model):
    key = models.CharField(max_length=64, primary_key=True)
    started_at = models.DateTimeField()
    count = models.PositiveSmallIntegerField(default=0)


class Session(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    account = models.ForeignKey(Account, on_delete=models.CASCADE)
    token_digest = models.CharField(max_length=64, unique=True)
    client = models.CharField(max_length=8)
    created_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True)

    class Meta:
        indexes = [
            models.Index(fields=["account", "-created_at"], condition=models.Q(revoked_at__isnull=True),
                         name="session_account_recent"),
        ]
        constraints = [
            models.CheckConstraint(condition=models.Q(client__in=CLIENTS), name="session_client"),
            models.CheckConstraint(condition=models.Q(expires_at__gt=models.F("created_at")), name="session_ttl"),
        ]


class StaffMember(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    phone = models.CharField(max_length=11, unique=True)
    display_name = models.CharField(max_length=80)
    role = models.CharField(max_length=16)
    scope = models.CharField(max_length=16, default="all")
    revision = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(phone__regex=r"^09[0-9]{9}$"), name="staff_mobile"),
            models.CheckConstraint(condition=models.Q(role__in=ROLES), name="staff_role"),
            models.CheckConstraint(condition=models.Q(scope="all") | models.Q(
                role__in=SCOPED_ROLES, scope__in=SPORTS), name="staff_scope"),
            models.CheckConstraint(condition=models.Q(revision__gt=0), name="staff_revision"),
        ]


class StaffCredential(models.Model):
    member = models.OneToOneField(StaffMember, primary_key=True, on_delete=models.CASCADE)
    password_hash = models.CharField(max_length=256)


class StaffSession(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    member = models.ForeignKey(StaffMember, on_delete=models.CASCADE)
    token_digest = models.CharField(max_length=64, unique=True)
    revision = models.PositiveIntegerField()
    created_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(expires_at__gt=models.F("created_at")), name="staff_ttl"),
        ]


class StaffAudit(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    actor = models.ForeignKey(StaffMember, null=True, on_delete=models.PROTECT)
    occurred_at = models.DateTimeField(auto_now_add=True)
    action = models.CharField(max_length=40)
    target_type = models.CharField(max_length=40)
    target_id = models.UUIDField()
    request_id = models.UUIDField()
    idempotency_key = models.UUIDField(default=uuid4, editable=False)
    reason = models.CharField(max_length=180)
    before = models.JSONField(null=True)
    after = models.JSONField(null=True)

    class Meta:
        indexes = [models.Index(fields=["-occurred_at", "-id"], name="staff_audit_recent"),
                   models.Index(fields=["target_type", "target_id", "-occurred_at"], name="audit_by_target")]
        constraints = [
            models.CheckConstraint(condition=~models.Q(reason=""), name="staff_audit_reason"),
            models.CheckConstraint(condition=models.Q(actor__isnull=False) |
                                   models.Q(action__in=("staff.provision", "staff.reset")), name="staff_actor"),
            models.UniqueConstraint(fields=["actor", "idempotency_key"], condition=models.Q(
                action__in=("staff.change", "staff.revoke")), name="staff_request_once"),
            models.UniqueConstraint(fields=["actor", "idempotency_key"], condition=models.Q(
                action__in=("account.status", "report.resolve")), name="moderation_request_once"),
        ]


class ViolationReport(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    reporter = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="submitted_reports")
    subject = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="received_reports")
    idempotency_key = models.UUIDField()
    category = models.CharField(max_length=16)
    description = models.CharField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=16, default="open")
    resolved_by = models.ForeignKey(StaffMember, null=True, on_delete=models.PROTECT)
    resolved_at = models.DateTimeField(null=True)
    reason = models.CharField(max_length=180, default="")

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["status", "-created_at", "-id"], name="report_queue")]
        constraints = [
            models.CheckConstraint(condition=~models.Q(reporter=models.F("subject")), name="report_not_self"),
            models.CheckConstraint(condition=models.Q(category__in=CATEGORIES), name="report_category"),
            models.CheckConstraint(condition=~models.Q(description=""), name="report_description"),
            models.UniqueConstraint(fields=["reporter", "idempotency_key"], name="report_once"),
            models.UniqueConstraint(fields=["reporter", "subject"], condition=models.Q(status="open"),
                                    name="report_one_pending"),
            models.CheckConstraint(condition=(
                models.Q(status="open", resolved_by__isnull=True, resolved_at__isnull=True, reason="") |
                (models.Q(status__in=DECISIONS, resolved_by__isnull=False, resolved_at__isnull=False,
                          resolved_at__gte=models.F("created_at")) & ~models.Q(reason=""))
            ), name="report_decision_complete"),
        ]
