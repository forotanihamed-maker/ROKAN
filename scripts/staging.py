"""Isolated Windows staging profile, distinct from dev and from ephemeral recovery tests."""

from contextlib import contextmanager, ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets
import shutil
import ssl
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.error import HTTPError, URLError
from urllib.request import build_opener, HTTPSHandler, ProxyHandler, Request
from uuid import UUID, uuid4

import psycopg
from psycopg import sql

import local_data as local
import stage_backup as backup

STAGE = local.HOME / "staging"
GUARD = local.HOME / "stage-restore-guard"
DESTINATION = Path(os.environ.get("ROKAN_STAGE_BACKUP_DIR", local.HOME / "stage-backups"))
ACTIVE = STAGE / "active.json"
STOP = STAGE / "stop"
PACKAGE = local.ROOT / "backend/dist/rokan.pyz"
OWNER, OTHER = UUID(int=101), UUID(int=102)
SAMPLE, SECOND = UUID(int=201), UUID(int=202)


def generate_certificate(directory):
    git = shutil.which("git.exe")
    openssl = shutil.which("openssl.exe")
    if not openssl and git:
        openssl = Path(git).resolve().parents[1] / "mingw64/bin/openssl.exe"
    if not openssl or not Path(openssl).is_file():
        raise SystemExit("Install Git for Windows or put openssl.exe in PATH.")
    config = directory / "tls.conf"
    config.write_text(
        "[req]\nprompt=no\ndistinguished_name=dn\nx509_extensions=ext\n"
        "[dn]\nCN=localhost\n[ext]\nsubjectAltName=IP:127.0.0.1,DNS:localhost\n"
        "basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\n"
        "extendedKeyUsage=serverAuth\n", encoding="ascii",
    )
    subprocess.run(
        [openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "7",
         "-config", config, "-keyout", directory / "server.key", "-out", directory / "server.crt"],
        check=True, timeout=60, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )


def connection(port, role, password):
    return dict(host=local.HOST, port=port, dbname="rokan", user="rokan_" + role,
                password=password, connect_timeout=5,
                options="-c statement_timeout=30000 -c lock_timeout=5000")


def configure_reader(port, keys):
    password = secrets.token_hex(24)
    with psycopg.connect(**connection(port, "admin", keys["admin"])) as conn:
        exists = conn.execute("SELECT 1 FROM pg_roles WHERE rolname='rokan_backup'").fetchone()
        statement = "ALTER ROLE rokan_backup LOGIN PASSWORD {}" if exists else "CREATE ROLE rokan_backup LOGIN PASSWORD {}"
        conn.execute(sql.SQL(statement).format(sql.Literal(password)))
        conn.execute("GRANT CONNECT ON DATABASE rokan TO rokan_backup")
        conn.execute("GRANT USAGE ON SCHEMA public TO rokan_backup")
        for table in (*backup.TABLES, "django_migrations"):
            conn.execute(sql.SQL("GRANT SELECT ON {} TO rokan_backup").format(sql.Identifier(table)))
    return password


def seed(owner, media):
    media.mkdir(exist_ok=True)
    with psycopg.connect(**owner) as conn:
        for file_id in (SAMPLE, SECOND):
            if conn.execute("SELECT 1 FROM vault_privatefile WHERE id=%s", (file_id,)).fetchone():
                continue
            content = secrets.token_bytes(2048)
            path = media / file_id.hex
            with path.open("xb") as file:
                file.write(content)
            conn.execute(
                "INSERT INTO vault_privatefile(id, owner_id, size, sha256, created_at) "
                "VALUES (%s, %s, %s, %s, now())",
                (file_id, OWNER, len(content), sha256(content).hexdigest()),
            )


def fetch(session, path, *, role=None, admin=False, body=None, idempotency_key=None):
    if not path.startswith("/") or path.startswith("//"):
        raise ValueError("Expected a relative staging path.")
    url = session["admin" if admin else "web"] + path
    context = ssl.create_default_context(cafile=session["cert"])
    opener = build_opener(ProxyHandler({}), HTTPSHandler(context=context))
    headers = {"Authorization": "Bearer " + session[role]} if role else {}
    if idempotency_key is not None:
        headers["Idempotency-Key"] = str(idempotency_key)
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    try:
        response = opener.open(Request(url, headers=headers, data=data), timeout=10)
    except HTTPError as error:
        response = error
    with response:
        return response.status, response.headers, response.read(2 * 1024 * 1024)


def stop_child(proc):
    if proc.poll() is None:
        proc.terminate()
    proc.wait(timeout=20)


def remove_package(path):
    # The Windows venv launcher can exit just before its child releases the zipapp.
    deadline = time.monotonic() + 10
    while True:
        try:
            path.unlink(missing_ok=True)
            return
        except PermissionError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.1)


def ports():
    values = set()
    while len(values) < 4:
        values.add(local.free_port())
    return tuple(values)


@contextmanager
def profile(directory, *, archive=None, persistent=False, short_links=False):
    pg, redis, web, admin = (55433, 56380, 8443, 8444) if persistent else ports()
    media = directory / "private-media"
    if archive is None and not GUARD.exists():
        GUARD.mkdir(parents=True)
        (GUARD / "ready").write_text(uuid4().hex, encoding="ascii")
    if not (GUARD / "ready").is_file():
        raise ValueError("Missing staging restore guard.")
    with local.services(directory, pg, redis) as (app, redis_process):
        keys = local.credentials(directory)
        owner = connection(pg, "migrate", keys["migrate"])
        if archive is None:
            seed(owner, media)
        else:
            backup.restore(owner, media, archive, GUARD)
        generate_certificate(directory)
        session = {
            "web": f"https://127.0.0.1:{web}", "admin": f"https://127.0.0.1:{admin}",
            "cert": str(directory / "server.crt"), "A": secrets.token_urlsafe(),
            "B": secrets.token_urlsafe(), "sample": str(SAMPLE),
            "reader": configure_reader(pg, keys), "port": pg,
        }
        env = {
            **os.environ, **app, "DJANGO_SECRET_KEY": secrets.token_urlsafe(64),
            "ROKAN_AUTH_SECRET": local.auth_secret(directory),
            "ROKAN_RESTORE_GUARD": str(GUARD),
            "ROKAN_PRIVATE_FILE_ROOT": str(media), "ROKAN_QUEUE_PREFIX": "rokan:stage",
            "ROKAN_STAGE_EXPIRY_TEST": "1" if short_links else "0",
        }
        server_env = {
            **env, "ROKAN_STAGE_TOKEN_A": session["A"], "ROKAN_STAGE_TOKEN_B": session["B"],
            "ROKAN_STAGE_ID_A": str(OWNER), "ROKAN_STAGE_ID_B": str(OTHER),
        }
        with ExitStack() as stack:
            # Keep dev builds or another test run from changing an active deployment.
            release = Path(stack.enter_context(TemporaryDirectory(prefix="release-", dir=directory)))
            shutil.copyfile(PACKAGE, release / "rokan.pyz")
            stack.callback(remove_package, release / "rokan.pyz")
            for site in ("web", "admin"):
                shutil.copytree(local.ROOT / "apps" / site / "dist", release / site, symlinks=True)
            server = subprocess.Popen(
                [sys.executable, "-u", Path(__file__).with_name("stage_server.py"), directory,
                 release, str(web), str(admin)], env=server_env,
            )
            stack.callback(stop_child, server)
            worker = subprocess.Popen([sys.executable, release / "rokan.pyz", "runworker"], env=env)
            stack.callback(stop_child, worker)
            for _ in range(90):
                if server.poll() is not None or worker.poll() is not None or redis_process.poll() is not None:
                    raise RuntimeError("Staging process exited at startup.")
                try:
                    if all(fetch(session, "/api/health/", admin=flag)[0] == 200 for flag in (False, True)):
                        break
                except (URLError, OSError):
                    pass
                time.sleep(0.5)
            else:
                raise TimeoutError("Staging TLS readiness check failed.")
            yield session, owner, env, (server, worker)


def backup_destination(path):
    if not path.is_absolute():
        raise ValueError("Choose an absolute backup destination outside the repository.")
    destination = path.resolve()
    if destination.is_relative_to(local.ROOT.resolve()):
        raise ValueError("Choose an absolute backup destination outside the repository.")
    live = STAGE.resolve()
    if destination.is_relative_to(live) or live.is_relative_to(destination):
        raise ValueError("Keep staging backups separate from the persistent profile.")
    return destination


def snapshot(directory, session, destination):
    return backup.capture(connection(session["port"], "backup", session["reader"]),
                          directory / "private-media", backup_destination(destination), GUARD)


def run():
    with profile(STAGE, persistent=True) as (session, _, _, processes):
        STOP.unlink(missing_ok=True)
        temp = STAGE / "active.tmp"
        temp.write_text(json.dumps(session), encoding="utf-8")
        temp.replace(ACTIVE)
        try:
            print("Staging ready:", session["web"], session["admin"], "Ctrl+C to stop.", flush=True)
            print("Local certificate:", session["cert"], flush=True)
            while not STOP.exists():
                if any(proc.poll() is not None for proc in processes):
                    raise RuntimeError("A staging process exited.")
                time.sleep(1)
        finally:
            ACTIVE.unlink(missing_ok=True)
            STOP.unlink(missing_ok=True)


def main():
    action, *args = sys.argv[1:]
    if action == "run":
        run()
    elif action == "stop":
        if ACTIVE.exists():
            STOP.touch()
            for _ in range(90):
                if not ACTIVE.exists() and not (STAGE / "postgres/postmaster.pid").exists():
                    return
                time.sleep(1)
            raise TimeoutError("Staging did not stop.")
    elif action == "backup":
        if not ACTIVE.exists():
            raise SystemExit("Start the local staging profile first.")
        session = json.loads(ACTIVE.read_text(encoding="utf-8"))
        print(snapshot(STAGE, session, DESTINATION))
    elif action in ("restore", "check"):
        from check_staging import check, check_restored
        if action == "check":
            check()
        elif len(args) == 1 and Path(args[0]).is_file():
            check_restored(Path(args[0]))
        else:
            raise SystemExit("Pass the full path of a staging backup file.")
    else:
        raise SystemExit("Expected run, stop, backup, restore or check.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
