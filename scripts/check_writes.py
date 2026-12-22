"""PostgreSQL acceptance tests. Run only inside the isolated check data cluster."""

from concurrent.futures import ThreadPoolExecutor
from functools import partial
import json
from pathlib import Path
import subprocess
import sys
from threading import Barrier
from uuid import UUID, uuid4

from django.db import IntegrityError, connection, connections, transaction
from django.db.models.signals import post_save
from django.test import RequestFactory

from contracts.http import write_response
from jobs.models import Operation, ProbeJob, ProbeReceipt, ProbeRequested, WriteReceipt
from jobs.operations import IdempotencyConflict, Outcome, execute_once
from jobs.outbox import dispatch_one, submit_probe
from jobs.queue import run_one
from rokan.tracing import RequestTraceMiddleware


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def verify_writes(manage):
    with connection.cursor() as cur:
        cur.execute("""
            SELECT has_table_privilege('jobs_operation', 'UPDATE'),
                   has_table_privilege('jobs_writereceipt', 'DELETE'),
                   has_column_privilege('jobs_proberequested', 'number', 'UPDATE')
        """)
        require(cur.fetchone() == (False, False, False), "Writer has excessive privileges")

    try:
        with transaction.atomic():
            WriteReceipt.objects.create(operation_id=uuid4(), status=202, data={})
    except IntegrityError:
        pass
    else:
        raise AssertionError("Orphan receipt accepted")

    actor, key = uuid4(), uuid4()
    submit = partial(submit_probe, actor_id=actor, key=key)
    start = Barrier(4, timeout=60)

    def contender(number):
        try:
            connection.ensure_connection()
            start.wait()
            return submit(request_id=uuid4(), number=number)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(contender, [23] * 4))
    saved = results[0]
    job_id = UUID(saved.data["job_id"])
    require(all(r == saved for r in results) and saved.status == 202, "Inconsistent replies")
    require(Operation.objects.count() == WriteReceipt.objects.count() == ProbeRequested.objects.count() == 1,
            "Concurrent attempts created duplicates")
    require(not ProbeJob.objects.filter(pk=job_id).exists(), "Delivery ran during submission")
    try:
        submit(request_id=uuid4(), number=24)
    except IdempotencyConflict:
        pass
    else:
        raise AssertionError("Key reused with another number")
    print("PASS concurrent requests, one receipt and event, conflicting content refused")

    def send(number):
        request = RequestFactory().post(
            "/internal-test/", HTTP_IDEMPOTENCY_KEY=str(key), HTTP_X_REQUEST_ID=str(uuid4())
        )
        handler = partial(submit_probe, actor_id=actor, number=number)
        response = RequestTraceMiddleware(lambda req: write_response(req, handler))(request)
        body = json.loads(response.content)
        require(response["X-Request-ID"] == body["request_id"], "Lost correlation")
        return response.status_code, body

    status, page = send(23)
    require(status == 202 and page["data"] == saved.data, "HTTP retry changed the receipt")
    status, conflict = send(24)
    require(status == 409 and conflict["error"]["code"] == "idempotency_conflict", "Not a conflict")
    require(page["request_id"] != conflict["request_id"], "Attempts have the same trace")

    # The child exits without cleanup after inserting the job but before marking its event.
    crashed = subprocess.run(
        [sys.executable, str(Path(__file__).with_name("check_data.py")), "crash-delivery"], timeout=180
    )
    require(crashed.returncode == 80, "Delivery did not reach the crash point")
    require(not ProbeJob.objects.filter(pk=job_id).exists(), "Partial delivery committed")
    require(ProbeRequested.objects.get(pk=job_id).delivered_at is None, "Pending event was lost")
    original = str(Operation.objects.get(pk=job_id).request_id)
    worker = subprocess.run(manage + ["runworker", "--once"], check=True, timeout=180, capture_output=True)
    require(original in worker.stderr.decode(), "Trace not propagated to worker")
    require(ProbeRequested.objects.get(pk=job_id).delivered_at is not None, "Delivery not confirmed")
    require(ProbeReceipt.objects.get(pk=job_id).result == 529, "Result not recovered")
    require(submit(request_id=uuid4(), number=23) == saved, "Completion altered the original response")
    require(dispatch_one() is None and run_one() is None, "Replay scheduled duplicate work")
    print("PASS HTTP 202/409, interrupted outbox delivery, recovery without Redis, stable replay")

    # Roll back after the operation, event and receipt have all been inserted.
    def abort(**kwargs):
        raise RuntimeError("Simulated rollback")

    fresh_key = uuid4()
    post_save.connect(abort, sender=WriteReceipt)
    try:
        submit(key=fresh_key, request_id=uuid4(), number=10)
    except RuntimeError as error:
        require(str(error) == "Simulated rollback", "Unexpected failure")
    else:
        raise AssertionError("Rollback was not triggered")
    finally:
        post_save.disconnect(abort, sender=WriteReceipt)
    require(not Operation.objects.filter(key=fresh_key).exists(), "Failed write claimed its key")
    require(ProbeRequested.objects.count() == 1 and WriteReceipt.objects.count() == 1,
            "Failed write left an event or receipt")
    fresh = submit(key=fresh_key, request_id=uuid4(), number=10)
    other = submit(actor_id=uuid4(), request_id=uuid4(), number=12)
    require(other != saved and fresh != saved, "Cross-actor or cross-key replay")

    def perform(operation):
        return Outcome(201, {"id": str(operation.id)})

    another = partial(execute_once, actor_id=actor, action="test.other.v1", key=key, perform=perform)
    created = another(payload={"b": 2, "a": 1}, request_id=uuid4())
    replayed = another(payload={"a": 1, "b": 2}, request_id=uuid4())
    require(created == replayed and created != saved, "Action isolation or canonicalization failed")

    with transaction.atomic():
        locked = ProbeRequested.objects.select_for_update().get(pk=fresh.data["job_id"])
        with ThreadPoolExecutor(max_workers=1) as pool:
            def independent_delivery():
                try:
                    return dispatch_one()
                finally:
                    connections.close_all()

            require(str(pool.submit(independent_delivery).result(timeout=30)) == other.data["job_id"],
                    "A locked event blocked a second worker")
    require(dispatch_one() == locked.pk and dispatch_one() is None, "Pending event not recovered")
    require(run_one() and run_one() and run_one() is None, "Unexpected job count")
    print("PASS foreign key, limited grants, rollback, actor/action isolation and independent workers")

    race_key = uuid4()
    start = Barrier(2, timeout=60)
    submit = partial(submit_probe, actor_id=actor, key=race_key)
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = {pool.submit(contender, number): number for number in (14, 17)}
        winners = []
        for future, number in futures.items():
            try:
                winners.append((future.result(timeout=90), number))
            except IdempotencyConflict:
                continue
    require(len(winners) == 1, "Conflicting concurrent commands both succeeded or failed")
    winner, number = winners[0]
    require(str(dispatch_one()) == winner.data["job_id"], "Delivered the losing request")
    require(dispatch_one() is None, "More than one event for a conflict")
    require(str(run_one()) == winner.data["job_id"], "Unexpected effect")
    require(ProbeReceipt.objects.get(pk=winner.data["job_id"]).result == number**2,
            "The original request was overwritten")
    print("PASS simultaneous different inputs, one winner and one conflict")
