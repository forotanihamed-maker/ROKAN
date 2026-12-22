import json
from uuid import UUID, uuid4

from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from jobs.operations import IdempotencyConflict
from jobs.outbox import submit_probe

# The local command has its own fixed principal. There is no client-supplied user ID.
LOCAL_ACTOR = UUID("6de90544-019c-49cc-a4a0-40b44acf2441")


class Command(BaseCommand):
    help = "Submit a scoped, replayable test job and print its original receipt."

    def add_arguments(self, parser):
        parser.add_argument("key", type=UUID)
        parser.add_argument("number", type=int)

    def handle(self, *args, **options):
        request_id = uuid4()
        try:
            result = submit_probe(
                actor_id=LOCAL_ACTOR, key=options["key"], request_id=request_id,
                number=options["number"],
            )
        except IdempotencyConflict as exc:
            raise CommandError(f"idempotency_conflict request_id={request_id}") from exc
        except ValueError as exc:
            raise CommandError(f"invalid_input request_id={request_id}") from exc
        except DatabaseError:
            raise CommandError(f"database_failure request_id={request_id}") from None
        return json.dumps({"status": result.status, "data": result.data}, sort_keys=True)
