from uuid import UUID

from django.core.management.base import BaseCommand, CommandError

from jobs.models import ProbeJob, ProbeRequested
from jobs.queue import enqueue


class Command(BaseCommand):
    help = "Queue a square calculation, or read its status using only the request UUID."

    def add_arguments(self, parser):
        parser.add_argument("request_id", type=UUID)
        parser.add_argument("number", nargs="?", type=int)

    def handle(self, *args, **options):
        key = options["request_id"]
        reservation = ProbeRequested.objects.filter(pk=key).first()
        if reservation is not None:
            if options["number"] not in (None, reservation.number):
                raise CommandError("This job already belongs to a different input.")
            if reservation.delivered_at is None:
                return f"{key} pending"
        elif options["number"] is not None:
            try:
                enqueue(key, options["number"])
            except ValueError as exc:
                raise CommandError(str(exc)) from exc
        try:
            job = ProbeJob.objects.select_related("receipt").get(pk=key)
        except ProbeJob.DoesNotExist as exc:
            raise CommandError("Unknown request ID.") from exc
        result = "pending" if job.completed_at is None else f"result={job.receipt.result}"
        return f"{job.pk} {result}"
