"""User-local Windows services. Production uses environment variables directly."""

import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from tempfile import TemporaryDirectory

import psycopg
from psycopg import sql
from redis import Redis
from redis.backoff import NoBackoff
from redis.exceptions import RedisError
from redis.retry import Retry

ROOT = Path(__file__).resolve().parents[1]
HOME = Path(os.environ["LOCALAPPDATA"]) / "ROKAN"
TOOLS = HOME / "data-tools"
DATA = HOME / "data"
PG = TOOLS / "pg" / "bin"
REDIS = TOOLS / "redis" / "redis-server.exe"
MANAGE = [sys.executable, str(ROOT / "backend" / "manage.py")]
HOST = "127.0.0.1"


def free_port():
    with socket.socket() as sock:
        sock.bind((HOST, 0))
        return sock.getsockname()[1]


def run(*args, timeout=180, **kwargs):
    subprocess.run(args, check=True, timeout=timeout, **kwargs)


def auth_secret(directory):
    # Keep phone limits and session lookups stable when the development process restarts.
    path = directory / "auth.key"
    if not path.exists():
        with path.open("x", encoding="ascii") as output:
            output.write(secrets.token_hex(32))
    key = path.read_text(encoding="ascii")
    if len(key) != 64:
        raise RuntimeError("Invalid local authentication key.")
    return key


def credentials(directory):
    path = directory / "credentials.json"
    if not path.exists():
        if (directory / "postgres").exists():
            raise RuntimeError("The cluster already exists. Restore its original credentials.")
        with path.open("x", encoding="utf-8") as file:
            json.dump({role: secrets.token_hex(24) for role in ("admin", "migrate", "app", "redis")}, file)
    return json.loads(path.read_text(encoding="utf-8"))


@contextmanager
def postgres(directory, port, passwords):
    cluster = directory / "postgres"
    ctl = PG / "pg_ctl.exe"
    if not (cluster / "PG_VERSION").exists():
        pwfile = directory / "init-password"
        pwfile.write_text(passwords["admin"], encoding="ascii")
        try:
            run(PG / "initdb.exe", "-D", cluster, "-U", "rokan_admin", "-A", "scram-sha-256",
                "--pwfile", pwfile, "--no-locale", "-E", "UTF8",
                stdout=subprocess.DEVNULL, timeout=600)
        finally:
            pwfile.unlink(missing_ok=True)
    run(ctl, "start", "-w", "-t", "120", "-D", cluster, "-l", directory / "postgres.log",
        "-o", f"-h {HOST} -p {port}")
    try:
        yield
    finally:
        run(ctl, "stop", "-D", cluster, "-m", "fast", "-w", "-t", "60")


@contextmanager
def redis_server(directory, port, password):
    config = directory / "redis.conf"
    config.write_text(
        f"bind {HOST}\nport {port}\nprotected-mode yes\nrequirepass {password}\n"
        'save ""\nappendonly no\nmaxclients 128\n', encoding="ascii"
    )
    with (directory / "redis.log").open("ab") as log:
        proc = subprocess.Popen(
            [REDIS, config.name], cwd=directory, stdout=log, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        try:
            client = Redis(
                host=HOST, port=port, password=password, socket_connect_timeout=1,
                socket_timeout=1, retry=Retry(NoBackoff(), 0),
            )
            for _ in range(60):
                if proc.poll() is not None:
                    raise RuntimeError(f"Redis stopped. See {directory / 'redis.log'}")
                try:
                    if client.ping():
                        break
                except RedisError:
                    time.sleep(0.25)
            else:
                raise TimeoutError("Redis did not become ready")
            yield proc
        finally:
            if proc.poll() is None:
                proc.terminate()
            proc.wait(timeout=15)


def prepare_database(port, passwords):
    with psycopg.connect(
        host=HOST, port=port, user="rokan_admin", password=passwords["admin"],
        dbname="postgres", autocommit=True, connect_timeout=5,
    ) as conn:
        for role in ("migrate", "app"):
            name = "rokan_" + role
            if not conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (name,)).fetchone():
                conn.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                    sql.Identifier(name), sql.Literal(passwords[role])
                ))
        if not conn.execute("SELECT 1 FROM pg_database WHERE datname = 'rokan'").fetchone():
            conn.execute("CREATE DATABASE rokan OWNER rokan_migrate")
        conn.execute("REVOKE ALL ON DATABASE rokan FROM PUBLIC")
        conn.execute("GRANT CONNECT ON DATABASE rokan TO rokan_app")

    env = {
        **os.environ, "ROKAN_DB_HOST": HOST, "ROKAN_DB_PORT": str(port),
        "ROKAN_DB_NAME": "rokan", "ROKAN_DB_USER": "rokan_migrate",
        "ROKAN_DB_PASSWORD": passwords["migrate"],
    }
    run(*MANAGE, "migrate", "--noinput", env=env)
    with psycopg.connect(host=HOST, port=port, user="rokan_migrate", password=passwords["migrate"],
                         dbname="rokan", connect_timeout=5) as conn:
        conn.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        conn.execute("GRANT USAGE ON SCHEMA public TO rokan_app")
        conn.execute("GRANT SELECT, INSERT, UPDATE (completed_at) ON jobs_probejob TO rokan_app")
        conn.execute("GRANT SELECT, INSERT ON jobs_probereceipt TO rokan_app")
        conn.execute("GRANT SELECT, INSERT ON jobs_operation, jobs_writereceipt TO rokan_app")
        conn.execute("GRANT SELECT, INSERT, UPDATE (delivered_at) ON jobs_proberequested TO rokan_app")
        conn.execute("GRANT SELECT, UPDATE (revoked_at, attempted_at, purged_at) ON vault_privatefile TO rokan_app")
        conn.execute("GRANT SELECT, INSERT ON accounts_privacydecision TO rokan_app")
        conn.execute("GRANT DELETE ON accounts_fitnessprofile TO rokan_app")
        conn.execute("GRANT SELECT, INSERT, UPDATE (phone, public_code, status, status_revision, status_changed_at, display_name, "
                     "settings_revision, show_name, allow_invites, motivation, training, challenges, results) "
                     "ON accounts_account TO rokan_app")
        conn.execute("GRANT SELECT, INSERT, UPDATE (description, status, resolved_at, resolved_by_id, reason) "
                     "ON accounts_violationreport TO rokan_app")
        conn.execute("GRANT SELECT, INSERT, UPDATE ON accounts_challenge, accounts_ratewindow TO rokan_app")
        conn.execute("GRANT SELECT, INSERT, UPDATE (revoked_at) ON accounts_session TO rokan_app")
        conn.execute("GRANT SELECT, INSERT, UPDATE (revision, age, height_cm, weight_kg, goal, level, "
                     "experience_months, days, location, equipment, photo) ON accounts_fitnessprofile TO rokan_app")
        conn.execute("GRANT SELECT ON django_migrations TO rokan_app")
        conn.execute("GRANT SELECT, UPDATE (role, scope, revision) ON accounts_staffmember TO rokan_app")
        conn.execute("GRANT SELECT ON accounts_staffcredential TO rokan_app")
        conn.execute("GRANT SELECT, INSERT, UPDATE (revoked_at) ON accounts_staffsession TO rokan_app")
        conn.execute("GRANT SELECT, INSERT ON accounts_staffaudit TO rokan_app")


def client_env(pg_port, redis_port, passwords):
    return {
        "ROKAN_DB_HOST": HOST, "ROKAN_DB_PORT": str(pg_port), "ROKAN_DB_NAME": "rokan",
        "ROKAN_DB_USER": "rokan_app", "ROKAN_DB_PASSWORD": passwords["app"],
        "ROKAN_REDIS_HOST": HOST, "ROKAN_REDIS_PORT": str(redis_port),
        "ROKAN_REDIS_PASSWORD": passwords["redis"], "ROKAN_QUEUE_PREFIX": "rokan:local",
        "ROKAN_OTP_CHANNEL": "local",
    }


@contextmanager
def services(directory, pg_port, redis_port):
    directory.mkdir(exist_ok=True, parents=True)
    keys = credentials(directory)
    with postgres(directory, pg_port, keys):
        prepare_database(pg_port, keys)
        with redis_server(directory, redis_port, keys["redis"]) as server:
            yield client_env(pg_port, redis_port, keys), server


def main():
    action, *args = sys.argv[1:]
    active = DATA / "client.json"
    stop = DATA / "stop"
    if action == "stop":
        if active.exists():
            stop.touch()
            for _ in range(90):
                if not active.exists():
                    break
                time.sleep(1)
            else:
                raise TimeoutError("The local data session did not shut down.")
        return
    if action == "manage":
        if not active.exists():
            raise SystemExit("Start the local data services first.")
        env = json.loads(active.read_text(encoding="utf-8"))
        if env != client_env(55432, 56379, {
            "app": env.get("ROKAN_DB_PASSWORD"), "redis": env.get("ROKAN_REDIS_PASSWORD")
        }):
            raise SystemExit("Invalid local service configuration. Restart the data services.")
        if args[:1] == ["localstaff"]:
            # Only the operator's local provisioning command can create staff credentials.
            env.update(ROKAN_DB_USER="rokan_migrate", ROKAN_DB_PASSWORD=credentials(DATA)["migrate"])
        raise SystemExit(subprocess.call(MANAGE + args, env={
            **os.environ, **env, "ROKAN_AUTH_SECRET": auth_secret(DATA),
        }))
    if not (PG / "pg_ctl.exe").exists() or not REDIS.exists():
        raise SystemExit("Run scripts/dev.ps1 setup data first.")
    if action == "run":
        started = False
        try:
            with services(DATA, 55432, 56379) as (env, server):
                stop.unlink(missing_ok=True)
                active.write_text(json.dumps(env), encoding="utf-8")
                started = True
                print("Local data ready. PostgreSQL 55432, Redis 56379. Ctrl+C to stop.", flush=True)
                reported = False
                while not stop.exists():
                    if server.poll() is not None and not reported:
                        print("Redis stopped. PostgreSQL remains available. Restart data to restore Redis.")
                        reported = True
                    time.sleep(1)
        finally:
            if started:
                active.unlink(missing_ok=True)
                stop.unlink(missing_ok=True)
    elif action == "check":
        from check_data import verify
        with TemporaryDirectory(prefix="rokan-check-") as tmp:
            pg_port, redis_port = free_port(), free_port()
            while redis_port == pg_port:
                redis_port = free_port()
            with services(Path(tmp), pg_port, redis_port) as (env, server):
                verify(env, server, credentials(Path(tmp))["migrate"])
    else:
        raise SystemExit("Expected run, stop, manage or check.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
