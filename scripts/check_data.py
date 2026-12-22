"""Exercise the actual Django worker against an isolated PostgreSQL and Redis pair."""

import os
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4

import django
from django.core.management import call_command
from django.core.management.utils import get_random_secret_key
from django.db import IntegrityError, connection, transaction
from django.db.models.signals import post_save
import psycopg

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))


def setup():
    os.environ["DJANGO_SETTINGS_MODULE"] = "rokan.settings"
    os.environ["DJANGO_SECRET_KEY"] = get_random_secret_key()
    django.setup()


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def crash_after_write(delivery=False):
    from jobs.models import ProbeJob, ProbeReceipt

    def stop(**kwargs):
        # Abrupt process loss with an INSERT in flight, before the completion update.
        os._exit(80 if delivery else 79)

    post_save.connect(stop, sender=ProbeJob if delivery else ProbeReceipt, weak=False)
    call_command("runworker", once=True)


def verify(env, server, owner_password):
    os.environ.update(env)
    setup()
    from jobs import signals
    from jobs.models import ProbeJob, ProbeReceipt
    from jobs.queue import enqueue, run_one

    manage = [sys.executable, str(BACKEND / "manage.py")]
    try:
        call_command("migrate", check_unapplied=True, interactive=False, verbosity=0)
        with connection.cursor() as cur:
            cur.execute("SELECT current_user, has_schema_privilege('public', 'CREATE')")
            require(cur.fetchone() == ("rokan_app", False), "Unexpected database privileges")

        try:
            with transaction.atomic():
                ProbeJob.objects.create(pk=uuid4(), number=0)
        except IntegrityError:
            pass
        else:
            raise AssertionError("Database accepted an invalid number")

        cache = signals.client()
        with transaction.atomic():
            enqueue(uuid4(), 11)
            transaction.set_rollback(True)
        require(not ProbeJob.objects.exists() and not cache.exists(signals.WAKE), "Leaked rollback")
        first, second = uuid4(), uuid4()
        enqueue(first, 7)
        enqueue(first, 7)
        try:
            enqueue(first, 8)
        except ValueError:
            pass
        else:
            raise AssertionError("Conflicting replay accepted")
        require(cache.llen(signals.WAKE) == 1 and 0 < cache.ttl(signals.WAKE) <= 60, "Wake-up lost")
        require(signals.heartbeat() and 0 < cache.ttl(signals.HEARTBEAT) <= 10, "No expiring state")
        print("PASS migrations, permissions, constraints, commit notifications and Redis TTL")

        enqueue(second, 9)
        with psycopg.connect(
            host=env["ROKAN_DB_HOST"], port=env["ROKAN_DB_PORT"], dbname=env["ROKAN_DB_NAME"],
            user=env["ROKAN_DB_USER"], password=env["ROKAN_DB_PASSWORD"], connect_timeout=5,
        ) as other:
            other.execute("SELECT id FROM jobs_probejob WHERE id = %s FOR UPDATE", (first,))
            require(run_one() == second, "Worker failed to skip locked job")
            require(run_one() is None, "Duplicate or locked job claimed")
        require(ProbeReceipt.objects.get(pk=second).result == 81, "Incorrect committed result")
        print("PASS independent connections, locked row skipped")

        from check_accounts import verify_accounts, verify_delivery_outage
        verify_accounts()
        from check_staff import verify_staff
        verify_staff({"host": env["ROKAN_DB_HOST"], "port": env["ROKAN_DB_PORT"], "dbname": "rokan",
                      "user": "rokan_migrate", "password": owner_password, "connect_timeout": 5})

        crashed = subprocess.run([sys.executable, __file__, "crash"], timeout=180)
        require(crashed.returncode == 79, "Worker did not reach the crash point")
        require(not ProbeReceipt.objects.filter(pk=first).exists(), "Partial effect survived")
        require(ProbeJob.objects.get(pk=first).completed_at is None, "Pending job lost")
        print("PASS worker terminated between writes, transaction rolled back")

        server.terminate()
        server.wait(timeout=20)
        require(not signals.heartbeat(), "Redis is still responding")
        verify_delivery_outage()
        require(ProbeReceipt.objects.get(pk=second).result == 81, "Redis loss erased a result")
        subprocess.run(manage + ["runworker", "--once"], check=True, timeout=180)
        stamp = ProbeJob.objects.get(pk=first).completed_at
        require(stamp and ProbeReceipt.objects.get(pk=first).result == 49, "Lost recovery")
        enqueue(first, 7)
        require(run_one() is None, "Completed request ran again")
        require(ProbeJob.objects.get(pk=first).completed_at == stamp, "Duplicate update")
        require(ProbeReceipt.objects.count() == 2, "Unexpected number of effects")
        print("PASS Redis stopped, worker restarted, two requests and exactly two results")

        # Also exercise the live worker loop, including a new submission during the outage.
        worker = subprocess.Popen(manage + ["runworker"])
        try:
            for number in (11, 37):
                key = uuid4()
                enqueue(key, number)
                deadline = time.monotonic() + 60
                while not ProbeReceipt.objects.filter(pk=key).exists():
                    require(worker.poll() is None, "Continuous worker exited")
                    require(time.monotonic() < deadline, "Worker failed to poll PostgreSQL")
                    time.sleep(0.25)
                require(ProbeReceipt.objects.get(pk=key).result == number**2, "Wrong result")
            require(ProbeReceipt.objects.count() == 4, "Unexpected result count after outage")
            print("PASS live worker accepts and completes new requests while Redis is offline")
        finally:
            if worker.poll() is None:
                worker.terminate()
            worker.wait(timeout=20)
        from check_writes import verify_writes
        verify_writes(manage)
    finally:
        connection.close()


if __name__ == "__main__" and sys.argv[1:] in (["crash"], ["crash-delivery"]):
    setup()
    crash_after_write(delivery=sys.argv[1] == "crash-delivery")
