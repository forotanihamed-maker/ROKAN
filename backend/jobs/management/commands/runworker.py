import logging
import time

from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, OperationalError, close_old_connections

from jobs import signals
from jobs.outbox import dispatch_one
from jobs.queue import run_one
from rokan.tracing import log_event
from vault.retention import purge


class Command(BaseCommand):
    help = "Deliver pending events and process PostgreSQL jobs. Redis shortens the idle wait."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Deliver at most one event and run at most one job.")

    def handle(self, *args, **options):
        try:
            self.run_worker(options["once"])
        except KeyboardInterrupt:
            self.stdout.write("Worker stopped.")
        except DatabaseError:
            log_event("worker.failed", level=logging.ERROR)
            raise CommandError("Worker database operation failed.") from None

    def run_worker(self, once):
        redis_ok = True
        sweep_at = 0
        while True:
            close_old_connections()
            try:
                if time.monotonic() >= sweep_at:
                    purge()
                    sweep_at = time.monotonic() + 60
                dispatch_one()
                key = run_one()
            except OperationalError:
                if once:
                    raise
                log_event("database.unavailable", level=logging.WARNING)
                time.sleep(2)
                continue

            if once:
                return

            available = signals.heartbeat()
            if available != redis_ok:
                log_event("redis.recovered" if available else "redis.unavailable", level=logging.WARNING)
                redis_ok = available
            if key is None:
                if available:
                    signals.wait_for_work()
                else:
                    time.sleep(1)
