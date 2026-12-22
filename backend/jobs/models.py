from uuid import uuid4

from django.db import models

from .domain import MAX_INPUT


class ProbeJob(models.Model):
    id = models.UUIDField(primary_key=True)
    number = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(number__range=(1, MAX_INPUT)), name="probe_number_range"
            )
        ]
        indexes = [
            models.Index(
                fields=["created_at", "id"],
                condition=models.Q(completed_at__isnull=True),
                name="pending_probes",
            )
        ]


class ProbeReceipt(models.Model):
    job = models.OneToOneField(
        ProbeJob, on_delete=models.PROTECT, primary_key=True, related_name="receipt"
    )
    result = models.PositiveBigIntegerField()


class Operation(models.Model):
    """The unique row serializes retries for one authorized actor and action."""

    id = models.UUIDField(primary_key=True, default=uuid4)
    actor_id = models.UUIDField()
    action = models.CharField(max_length=64)
    key = models.UUIDField()
    input_digest = models.CharField(max_length=64)
    request_id = models.UUIDField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["actor_id", "action", "key"], name="unique_actor_action_key"),
            models.CheckConstraint(condition=~models.Q(action=""), name="operation_action_present"),
        ]


class WriteReceipt(models.Model):
    operation = models.OneToOneField(Operation, primary_key=True, on_delete=models.PROTECT)
    status = models.PositiveSmallIntegerField()
    data = models.JSONField()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(status__range=(200, 299)), name="receipt_success"),
        ]


class ProbeRequested(models.Model):
    """Typed transactional outbox for the probe, one event per accepted operation."""

    operation = models.OneToOneField(Operation, primary_key=True, on_delete=models.PROTECT)
    number = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    delivered_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(number__range=(1, MAX_INPUT)), name="requested_number_range"
            ),
        ]
        indexes = [
            models.Index(
                fields=["created_at", "operation"],
                condition=models.Q(delivered_at__isnull=True),
                name="pending_probe_events",
            ),
        ]
