"""Install the two pinned Windows x64 development servers, without system services."""

import hashlib
import io
import os
from pathlib import Path
import socket
import tarfile
import time
import urllib.error
import urllib.request
import zipfile

TOOLS = Path(os.environ["LOCALAPPDATA"]) / "ROKAN" / "data-tools"


def fetch(url, expected):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                payload = response.read(64 * 1024 * 1024)
            break
        except (urllib.error.URLError, ConnectionError, TimeoutError) as exc:
            cause = getattr(exc, "reason", exc)
            if attempt == 2 or not isinstance(cause, (socket.gaierror, ConnectionError, TimeoutError)):
                raise
            time.sleep(2**attempt)
    if hashlib.sha256(payload).hexdigest() != expected:
        raise RuntimeError(f"Unexpected checksum for {url}")
    return zipfile.ZipFile(io.BytesIO(payload))


def install():
    pg = TOOLS / "pg"
    redis = TOOLS / "redis"
    pg_files = ("bin/postgres.exe", "bin/pg_ctl.exe", "bin/initdb.exe", "share/postgres.bki")
    if not all((pg / name).is_file() for name in pg_files):
        with fetch(
            "https://repo.maven.apache.org/maven2/io/zonky/test/postgres/"
            "embedded-postgres-binaries-windows-amd64/17.12.0/"
            "embedded-postgres-binaries-windows-amd64-17.12.0.jar",
            "bebadbe868ed53adb1c12033a381e41005915205ea9fedaa2349f5467fa7016b",
        ) as jar:
            archive = jar.read(next(n for n in jar.namelist() if n.endswith((".txz", ".tar.xz"))))
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:xz") as tar:
            for item in tar:
                if not item.isfile():
                    continue
                dest = (pg / item.name).resolve()
                if not dest.is_relative_to(pg.resolve()):
                    raise ValueError("Invalid archive member")
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(tar.extractfile(item).read())

    if not all((redis / name).is_file() for name in ("redis-server.exe", "msys-2.0.dll")):
        redis.mkdir(parents=True, exist_ok=True)
        with fetch(
            "https://github.com/redis-windows/redis-windows/releases/download/"
            "8.12.2/Redis-8.12.2-Windows-x64-msys2.zip",
            "885bbe7c561448d65b7330a74b173a215a9003ef6299eaf765d6e0f9f775c16a",
        ) as archive:
            for name in archive.namelist():
                if Path(name).suffix.lower() in (".dll", ".exe"):
                    (redis / Path(name).name).write_bytes(archive.read(name))
    print("Local PostgreSQL and Redis binaries ready.")


if __name__ == "__main__":
    install()
