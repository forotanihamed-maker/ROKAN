"""Local probe event and delivery to the existing PostgreSQL worker queue."""

from uuid import UUID

from django.db import transaction
from django.utils import timezone

from rokan.tracing import log_event, trace

from . import signals
from .domain import validate_number
from .models import ProbeJob, ProbeRequested
from .operations import Outcome, execute_once


def submit_probe(*, actor_id: UUID, key: UUID, request_id: UUID, number: int) -> Outcome:
    validate_number(number)

    def accept(operation):
        ProbeRequested.objects.create(operation=operation, number=number)
        transaction.on_commit(lambda: signals.notify(request_id))
        accepted_at = operation.created_at.isoformat().replace("+00:00", "Z")
        return Outcome(202, {"job_id": str(operation.pk), "accepted_at": accepted_at})

    return execute_once(
        actor_id=actor_id, action="probe.submit.v1", key=key, request_id=request_id,
        payload={"number": number}, perform=accept,
    )


@transaction.atomic
def dispatch_one():
    event = (
        ProbeRequested.objects.select_related("operation")
        .select_for_update(of=("self",), skip_locked=True)
        .filter(delivered_at__isnull=True)
        .order_by("created_at", "operation_id")
        .first()
    )
    if event is None:
        return None

    # Both tables use the same database. Neither write survives a mid-delivery crash.
    request_id = event.operation.request_id
    with trace(request_id, failure="outbox.failed"):
        ProbeJob.objects.create(id=event.operation_id, number=event.number)
        event.delivered_at = timezone.now()
        event.save(update_fields=["delivered_at"])
        transaction.on_commit(lambda: log_event("outbox.delivered", request_id=request_id))
        return event.operation_id
