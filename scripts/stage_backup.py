"""Bounded, Windows-user protected snapshots of the A12 test schema and private objects."""

from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from uuid import UUID, uuid4
from zipfile import ZipFile

import psycopg
from psycopg import sql

# FK order. Never import DDL, role definitions, credentials, or cache contents.
TABLES = (
    "jobs_probejob", "jobs_probereceipt", "jobs_operation", "jobs_writereceipt",
    "jobs_proberequested", "vault_privatefile", "accounts_account", "accounts_fitnessprofile",
    "accounts_staffmember", "accounts_staffaudit", "accounts_violationreport", "accounts_privacydecision",
)
MAX_SIZE = 32 * 1024 * 1024


def protect(data, *, decrypt=False):
    """Use the Windows user profile key. Never persist an unencrypted archive or a key."""
    operation = "Unprotect" if decrypt else "Protect"
    command = """
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Security
$m = New-Object IO.MemoryStream
[Console]::OpenStandardInput().CopyTo($m)
$r = [Security.Cryptography.ProtectedData]::OPERATION(
    $m.ToArray(), $null, [Security.Cryptography.DataProtectionScope]::CurrentUser)
[Console]::OpenStandardOutput().Write($r, 0, $r.Length)
""".replace("OPERATION", operation)
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
        input=data, capture_output=True, timeout=60,
    )
    if result.returncode or not result.stdout:
        raise ValueError("Windows could not verify or protect this backup.")
    return result.stdout


def _version(conn):
    migrations = conn.execute("SELECT app, name FROM django_migrations ORDER BY app, name").fetchall()
    tables = conn.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public'").fetchall()
    # A restore never reactivates a session or an outstanding verification code.
    transient = {"accounts_session", "accounts_challenge", "accounts_ratewindow",
                 "accounts_staffcredential", "accounts_staffsession"}
    if {t[0] for t in tables} != {*TABLES, *transient, "django_migrations"}:
        raise ValueError("Update the snapshot table list before backing up this schema.")
    return {"format": 1, "postgres": conn.info.server_version // 10000,
            "migrations": [list(row) for row in migrations]}


def guard_state(conn, guard):
    """Only snapshots including all later revocations/deletions may become a live profile."""
    lineage = UUID((guard / "ready").read_text(encoding="ascii"))
    for entry in guard.iterdir():
        if entry.name == "ready":
            continue
        if not conn.execute("SELECT 1 FROM accounts_privacydecision WHERE id=%s", (UUID(entry.name),)).fetchone():
            raise ValueError("Snapshot predates a consent withdrawal or account deletion.")
    return lineage.hex


def _files(conn):
    rows = conn.execute("SELECT id, size, sha256 FROM vault_privatefile WHERE owner_id IN (%s, %s) ORDER BY id LIMIT 257",
                        (UUID(int=101), UUID(int=102))).fetchall()
    if len(rows) > 256:
        raise ValueError("Too many objects for the local staging snapshot.")
    return [(file_id.hex, size, digest) for file_id, size, digest in rows]


def _verify(content, size, digest):
    if len(content) != size or sha256(content).hexdigest() != digest:
        raise ValueError("Private file does not match its stored metadata.")


def capture(dsn, media, destination, guard):
    destination = destination.resolve()
    live = media.parent.resolve()
    if destination.is_relative_to(live) or live.is_relative_to(destination):
        raise ValueError("The backup destination must be separate from the live profile.")
    destination.mkdir(parents=True, exist_ok=True)
    data = BytesIO()
    with psycopg.connect(**dsn) as conn, ZipFile(data, "w") as archive:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        archive.writestr("schema.json", json.dumps({**_version(conn), "lineage": guard_state(conn, guard)}))
        for table in TABLES:
            statement = sql.SQL("COPY {} TO STDOUT WITH (FORMAT binary)").format(sql.Identifier(table))
            if table == "vault_privatefile":
                # Real training media are deliberately transient. Only the two A12 fixtures are restorable.
                statement = sql.SQL("COPY (SELECT * FROM vault_privatefile WHERE owner_id IN ({}, {})) "
                                    "TO STDOUT WITH (FORMAT binary)").format(
                                        sql.Literal(UUID(int=101)), sql.Literal(UUID(int=102)))
            with archive.open(table, "w") as output, conn.cursor().copy(statement) as stream:
                for block in stream:
                    if data.tell() + len(block) > MAX_SIZE:
                        raise ValueError("Local snapshot exceeds 32 MiB.")
                    output.write(block)
        for name, size, digest in _files(conn):
            source = media / name
            if data.tell() + size > MAX_SIZE or source.is_symlink() or source.resolve().parent != media.resolve():
                raise ValueError("Invalid local object or oversized snapshot.")
            with source.open("rb") as file:
                content = file.read(size + 1)
            _verify(content, size, digest)
            archive.writestr("files/" + name, content)
    if data.tell() > MAX_SIZE:
        raise ValueError("Local snapshot exceeds 32 MiB.")
    encrypted = protect(data.getvalue())
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = destination / f"rokan-{stamp}-{uuid4().hex}.rokan-backup"
    with TemporaryDirectory(dir=destination) as tmp:
        pending = Path(tmp) / "pending"
        pending.write_bytes(encrypted)
        if protect(pending.read_bytes(), decrypt=True) != data.getvalue():
            raise ValueError("Backup verification failed.")
        pending.rename(target)
    return target


def restore(dsn, media, path, guard):
    """Only for a new, empty, offline profile. A failed trial is discarded as a whole."""
    if media.exists():
        raise ValueError("Restore requires a new private file directory.")
    with path.open("rb") as file:
        encrypted = file.read(MAX_SIZE + 65537)
    if not encrypted or len(encrypted) > MAX_SIZE + 65536:
        raise ValueError("Invalid backup size.")
    data = protect(encrypted, decrypt=True)
    with ZipFile(BytesIO(data)) as archive, psycopg.connect(**dsn) as conn:
        if sum(item.file_size for item in archive.infolist()) > MAX_SIZE:
            raise ValueError("Oversized backup.")
        schema = json.loads(archive.read("schema.json"))
        lineage = schema.pop("lineage", None)
        if schema != _version(conn):
            raise ValueError("Snapshot requires the same PostgreSQL major and migration set.")
        for table in TABLES:
            nonempty = sql.SQL("SELECT 1 FROM {} LIMIT 1").format(sql.Identifier(table))
            if conn.execute(nonempty).fetchone():
                raise ValueError("Restore requires an empty database.")
        for table in TABLES:
            statement = sql.SQL("COPY {} FROM STDIN WITH (FORMAT binary)").format(sql.Identifier(table))
            with conn.cursor().copy(statement) as stream:
                stream.write(archive.read(table))
        conn.execute("SET CONSTRAINTS ALL IMMEDIATE")
        if lineage != guard_state(conn, guard):
            raise ValueError("Snapshot and restore guard are not from the same profile.")
        expected = {"schema.json", *TABLES}
        media.mkdir()
        for name, size, digest in _files(conn):
            expected.add("files/" + name)
            content = archive.read("files/" + name)
            _verify(content, size, digest)
            with (media / name).open("xb") as file:
                file.write(content)
        if sorted(archive.namelist()) != sorted(expected):
            raise ValueError("Unexpected or duplicate archive entries.")
