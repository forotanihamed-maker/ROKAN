"""Only short, transactional database effects belong inside run_one()."""

from uuid import UUID

from django.db import transaction
from django.utils import timezone

from rokan.tracing import log_event

from . import signals
from .domain import square, validate_number
from .models import ProbeJob, ProbeReceipt, ProbeRequested


def enqueue(key: UUID, number: int):
    if not isinstance(key, UUID):
        raise ValueError("A request UUID is required.")
    validate_number(number)
    job, created = ProbeJob.objects.get_or_create(pk=key, defaults={"number": number})
    if job.number != number:
        raise ValueError("This request ID already belongs to a different input.")
    if created:
        transaction.on_commit(signals.notify)
    return job


@transaction.atomic
def run_one():
    job = (
        ProbeJob.objects.select_for_update(skip_locked=True)
        .filter(completed_at__isnull=True)
        .order_by("created_at", "pk")
        .first()
    )
    if job is None:
        return None

    # A broken connection rolls back both writes and releases the row lock.
    ProbeReceipt.objects.create(job=job, result=square(job.number))
    job.completed_at = timezone.now()
    job.save(update_fields=["completed_at"])
    origin = (
        ProbeRequested.objects.filter(pk=job.pk)
        .values_list("operation__request_id", flat=True).first()
    )
    transaction.on_commit(lambda: log_event("worker.completed", request_id=origin))
    return job.pk
