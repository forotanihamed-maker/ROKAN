"""Idempotency for authorized, validated writes in one PostgreSQL transaction."""

from dataclasses import dataclass
from hashlib import sha256
import json
import logging
import re
from typing import Callable
from uuid import UUID

from django.db import transaction

from rokan.tracing import log_event, trace

from .models import Operation, WriteReceipt


class IdempotencyConflict(Exception):
    """The same principal already used this operation key with another payload."""


@dataclass(frozen=True)
class Outcome:
    status: int
    data: dict


def _encode(data):
    if not isinstance(data, dict) or not all(isinstance(k, str) for k in data):
        raise ValueError("Expected a JSON object.")
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def execute_once(
    *, actor_id: UUID, action: str, key: UUID, request_id: UUID,
    payload: dict, perform: Callable[[Operation], Outcome],
) -> Outcome:
    # Callers must check scope and permission again before every retry.
    if not all(isinstance(value, UUID) for value in (actor_id, key, request_id)):
        raise ValueError("UUIDs required for actor, key and trace.")
    if not isinstance(action, str) or not re.fullmatch(r"[a-z][a-z0-9_.]{0,63}", action):
        raise ValueError("Invalid operation name.")
    digest = sha256(_encode(payload)).hexdigest()

    with transaction.atomic():
        # A concurrent insert waits on the unique index. A rollback leaves no claim.
        operation, created = Operation.objects.get_or_create(
            actor_id=actor_id, action=action, key=key,
            defaults={"input_digest": digest, "request_id": request_id},
        )
        if operation.input_digest != digest:
            log_event("write.conflict", level=logging.WARNING, request_id=request_id)
            raise IdempotencyConflict()
        if not created:
            receipt = WriteReceipt.objects.get(pk=operation.pk)
            log_event("write.replayed", request_id=request_id)
            return Outcome(receipt.status, receipt.data)

        with trace(request_id, failure="write.failed"):
            result = perform(operation)
            if type(result.status) is not int or not 200 <= result.status < 300:
                raise ValueError("Only successful writes may commit.")
            # Persist only the stable, non-secret projection, never the incoming request.
            data = json.loads(_encode(result.data))
            WriteReceipt.objects.create(operation=operation, status=result.status, data=data)
        transaction.on_commit(lambda: log_event("write.committed", request_id=request_id))
        return Outcome(result.status, data)
