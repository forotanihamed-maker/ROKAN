"""Exercise HTTPS, private access, and recovery without changing the persistent profile."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from unittest.mock import patch
from uuid import UUID, uuid4

import psycopg

import staging as stage
import stage_backup as backup


def require(condition, label):
    if not condition:
        raise AssertionError(label)


def link(session, file_id, seconds):
    code, headers, data = stage.fetch(session, f"/api/v1/files/{file_id}/link/", role="A")
    require(code == 200 and "no-store" in headers["Cache-Control"], "Link issuance failed")
    info = json.loads(data)["data"]
    require(info["expires_in"] == seconds, "Unexpected link lifetime")
    return info["url"]


def denied(session, path, role=None):
    status, headers, data = stage.fetch(session, path, role=role)
    require(status == 404 and "no-store" in headers["Cache-Control"], "Unauthorized file response")
    require(json.loads(data)["error"]["code"] == "file_unavailable", "Unexpected access error")


def exercise_access(session, owner, root):
    for admin in (False, True):
        status, _, page = stage.fetch(session, "/", admin=admin)
        require(status == 200 and b'dir="rtl"' in page, "Missing React build")
        assets = stage.local.ROOT / "apps" / ("admin" if admin else "web") / "dist/assets"
        for pattern, mime in (
            ("Vazirmatn-*.ttf", "font/ttf"),
            ("OFL-*.txt", "text/plain"),
            ("boxing-*.webp", "image/webp"),
        ):
            [item] = assets.glob(pattern)
            status, headers, body = stage.fetch(session, "/assets/" + item.name, admin=admin)
            require(status == 200 and headers.get_content_type() == mime, "Incorrect public asset response")
            require(body == item.read_bytes(), "Staged public asset differs from the build")
        status, headers, data = stage.fetch(session, "/api/v1/samples/lessons/?limit=2", admin=admin)
        require(status == 200 and len(json.loads(data)["data"]) == 2, "Lesson API failed")
        require(headers["X-Request-ID"] == json.loads(data)["request_id"], "Lost request ID")
    print("PASS HTTPS web, admin, public font, license, WebP and API with certificate verification")

    file_id = stage.SAMPLE
    path = f"/api/v1/files/{file_id}"
    content = (root / "private-media" / file_id.hex).read_bytes()
    denied(session, path + "/link/")
    denied(session, path + "/link/", "B")
    denied(session, path + "/content/", "A")
    require(stage.fetch(session, "/private-media/" + file_id.hex, role="A")[0] == 404,
            "Private directory exposed as a static path")

    url = link(session, file_id, 2)
    status, headers, data = stage.fetch(session, url, role="A")
    require(status == 200 and data == content, "Owner download does not match the source")
    require("no-store" in headers["Cache-Control"] and "attachment" in headers["Content-Disposition"],
            "Unexpected file caching or rendering")
    denied(session, url, "B")
    denied(session, url)
    denied(session, url + "x", "A")
    denied(session, url + "&token=again", "A")
    denied(session, url.replace(str(file_id), str(stage.SECOND)), "A")
    time.sleep(2.1)
    denied(session, url, "A")
    print("PASS owner with link, denied anonymous/foreign access, tampering and actual expiry")

    url = link(session, stage.SECOND, 2)
    require(stage.fetch(session, url, role="A")[0] == 200, "Missing second object")
    with psycopg.connect(**owner) as conn:
        conn.execute("UPDATE vault_privatefile SET revoked_at=now() WHERE id=%s", (stage.SECOND,))
    denied(session, url, "A")
    denied(session, f"/api/v1/files/{stage.SECOND}/link/", "A")
    print("PASS revoked grant rejects previous URL and new link issuance")
    return content


def exercise_staff(session, owner, env):
    from check_staff import fixtures

    identities, password = fixtures(owner)
    phone = identities["system"][1]
    status, _, receipt = stage.fetch(session, "/api/v1/staff/challenges/", admin=True,
                                     body={"phone": phone, "password": password})
    require(status == 202, "Staff password rejected")
    identifier = UUID(json.loads(receipt)["data"]["challenge_id"])
    with stage.local.Redis(host=stage.local.HOST, port=int(env["ROKAN_REDIS_PORT"]),
                           password=env["ROKAN_REDIS_PASSWORD"], socket_timeout=3,
                           socket_connect_timeout=1) as inbox:
        key = f"{env['ROKAN_QUEUE_PREFIX']}:otp:{identifier.hex}"
        code, _ = inbox.pipeline().get(key).delete(key).execute()
    status, _, result = stage.fetch(session, "/api/v1/staff/verify/", admin=True, body={
        "phone": phone, "challenge_id": str(identifier), "code": code.decode("ascii"),
    })
    require(status == 200, "Staff code rejected")
    auth = {**session, "operator": json.loads(result)["data"]["access_token"]}
    change = "/api/v1/staff/access/" + identities["editor"][0] + "/"
    status, _, _ = stage.fetch(auth, change, role="operator", admin=True, idempotency_key=uuid4(), body={
        "action": "change", "role": "coach", "scope": "mma", "revision": 1, "reason": "تغییر گروه تمرین",
    })
    require(status == 200, "Staff change failed over HTTPS")
    require(stage.fetch(auth, "/api/v1/me/", role="operator")[0] == 401, "Staff session accessed athlete")
    print("PASS A16 staff login, role change and separated HTTPS sessions")
    status, _, listing = stage.fetch(auth, "/api/v1/admin/reports/", admin=True, role="operator",
                                     body={"page": 1, "query": "", "status": "open"})
    require(status == 200, "Report queue unavailable")
    case = json.loads(listing)["data"]["items"][0]
    endpoint = "/api/v1/admin/reports/" + case["id"] + "/resolve/"
    status, _, _ = stage.fetch(auth, endpoint, admin=True, role="operator", idempotency_key=uuid4(),
                               body={"status": "dismissed", "reason": "آزمون رسیدگی"})
    require(status == 200, "Failed to resolve test report")
    endpoint = "/api/v1/admin/accounts/" + case["subject"]["id"] + "/status/"
    status, _, _ = stage.fetch(auth, endpoint, admin=True, role="operator", idempotency_key=uuid4(),
                               body={"status": "suspended", "reason": "آزمون تعلیق", "revision": 1})
    require(status == 200, "Failed to suspend second athlete")
    print("PASS A17 HTTPS report, decision and suspension")


def exercise_accounts(session, owner, root, env):
    # Keep test credentials confined to this disposable process.
    session = session.copy()
    accounts = []
    require(stage.fetch(session, "/api/v1/me/", role="A")[0] == 401, "A12 identity became an account")
    for role, phone in (("first", "09000000001"), ("second", "09000000002"), ("deleting", "09000000003")):
        status, _, receipt = stage.fetch(session, "/api/v1/auth/challenges/",
                                         body={"phone": phone, "purpose": "register"})
        require(status == 202, "HTTPS challenge unavailable")
        challenge = UUID(json.loads(receipt)["data"]["challenge_id"])
        key = f"{env['ROKAN_QUEUE_PREFIX']}:otp:{challenge.hex}"
        with stage.local.Redis(host=stage.local.HOST, port=int(env["ROKAN_REDIS_PORT"]),
                               password=env["ROKAN_REDIS_PASSWORD"], socket_timeout=3,
                               socket_connect_timeout=1) as inbox:
            code, _ = inbox.pipeline().get(key).delete(key).execute()
        require(code and len(code) == 6, "Local message was not delivered")
        status, _, response = stage.fetch(session, "/api/v1/auth/verify/", body={
            "phone": phone, "code": code.decode("ascii"), "challenge_id": str(challenge), "client": "web",
        })
        require(status == 200, "HTTPS code confirmation failed")
        data = json.loads(response)["data"]
        session[role] = data["access_token"]
        status, _, response = stage.fetch(session, "/api/v1/me/", role=role)
        require(status == 200 and json.loads(response)["data"] == data["account"], "Account read mismatch")
        accounts.append(UUID(data["account"]["id"]))

    profile = {"age": 36, "height_cm": 171, "weight_kg": "71.2", "experience_months": 5,
               "goal": "fitness", "level": "beginner", "days": ["sat"], "location": "home", "equipment": []}
    status, _, response = stage.fetch(session, "/api/v1/me/fitness/save/", role="first", body={
        "revision": 0, "profile": profile, "photo": None,
    })
    require(status == 200 and json.loads(response)["data"]["profile"] == profile, "HTTPS fitness save failed")
    status, _, response = stage.fetch(session, "/api/v1/me/fitness/", role="second")
    require(status == 200 and json.loads(response)["data"]["profile"] is None, "HTTPS profile crossed accounts")

    _, _, settings = stage.fetch(session, "/api/v1/me/settings/", role="second")
    other = json.loads(settings)["data"]
    code = other.pop("public_code")
    other["options"]["training"] = True
    require(stage.fetch(session, "/api/v1/me/settings/save/", role="second", body=other)[0] == 200,
            "Settings could not be saved")
    require(stage.fetch(session, "/api/v1/me/reports/create/", role="first", idempotency_key=uuid4(), body={
        "public_code": code, "category": "other", "description": "گزارش آزمایشی",
    })[0] == 200, "HTTPS report could not be filed")

    for role in ("first", "deleting"):
        for revision, choice in enumerate(("storage", "upload")):
            require(stage.fetch(session, "/api/v1/me/privacy/save/", role=role, body={
                "revision": revision, "policy": 1, "choice": choice, "enabled": True,
            })[0] == 200, "Could not authorize a private file")
    content = (root / "private-media" / stage.SAMPLE.hex).read_bytes()
    file_id = uuid4()
    (root / "private-media" / file_id.hex).write_bytes(content)
    with psycopg.connect(**owner) as conn:
        conn.execute("INSERT INTO vault_privatefile(id, owner_id, size, sha256, created_at) "
                     "VALUES (%s, %s, %s, %s, now())",
                     (file_id, accounts[0], len(content), sha256(content).hexdigest()))
    path = f"/api/v1/files/{file_id}/link/"
    denied(session, path, "second")
    status, _, response = stage.fetch(session, path, role="first")
    require(status == 200, "Live owner could not issue a private link")
    url = json.loads(response)["data"]["url"]
    require(stage.fetch(session, url, role="first")[2] == content, "Account file read failed")
    denied(session, url, "second")
    require(stage.fetch(session, "/api/v1/me/privacy/save/", role="first", body={
        "revision": 2, "policy": 1, "choice": "upload", "enabled": False,
    })[0] == 200, "Could not revoke upload")
    denied(session, url, "first")
    denied(session, path, "first")
    require(not (root / "private-media" / file_id.hex).exists(), "Withdrawn upload was left on disk")
    require(stage.fetch(session, "/api/v1/auth/logout/", role="first", body={})[0] == 200,
            "HTTPS logout failed")
    denied(session, path, "first")
    require(stage.fetch(session, "/api/v1/me/", role="first")[0] == 401, "Logout retained access")
    print("PASS A14 packaged HTTPS API, distinct accounts, private media ownership and logout")
    return accounts, session["deleting"]


def exercise_deletion(session, owner, root, env, account, token):
    auth = {**session, "closing": token}
    content = b"temporary-training-file"
    file_id = uuid4()
    path = root / "private-media" / file_id.hex
    path.write_bytes(content)
    with psycopg.connect(**owner) as conn:
        conn.execute("INSERT INTO vault_privatefile(id, owner_id, size, sha256, created_at) "
                     "VALUES (%s, %s, %s, %s, now())",
                     (file_id, account, len(content), sha256(content).hexdigest()))
    status, _, receipt = stage.fetch(auth, "/api/v1/me/deletion/challenge/", role="closing", body={})
    require(status == 202, "Deletion challenge failed")
    identifier = UUID(json.loads(receipt)["data"]["challenge_id"])
    with stage.local.Redis(host=stage.local.HOST, port=int(env["ROKAN_REDIS_PORT"]),
                           password=env["ROKAN_REDIS_PASSWORD"], socket_timeout=3,
                           socket_connect_timeout=1) as inbox:
        key = f"{env['ROKAN_QUEUE_PREFIX']}:otp:{identifier.hex}"
        code, _ = inbox.pipeline().get(key).delete(key).execute()
    link_path = f"/api/v1/files/{file_id}/link/"
    status, _, response = stage.fetch(auth, link_path, role="closing")
    require(status == 200, "No live link for closure test")
    url = json.loads(response)["data"]["url"]
    require(stage.fetch(auth, url, role="closing")[2] == content, "Expected live training file")
    status, _, response = stage.fetch(auth, "/api/v1/me/deletion/confirm/", role="closing", body={
        "challenge_id": str(identifier), "code": code.decode("ascii"), "confirm": True,
    })
    require(status == 200 and json.loads(response)["data"]["pending_files"] == 0, "Closure incomplete")
    denied(auth, url, "closing")
    denied(auth, link_path, "closing")
    require(not path.exists() and stage.fetch(auth, "/api/v1/me/", role="closing")[0] == 401,
            "Deletion retained session or private media")
    print("PASS A18 HTTPS withdrawal, rejected old link, closed account and deleted bytes")


def check_restored(archive, *, expected=None):
    with TemporaryDirectory(prefix="rokan-restored-") as tmp:
        with stage.profile(Path(tmp), archive=archive) as (session, owner, _, _):
            status, _, data = stage.fetch(session, link(session, stage.SAMPLE, 300), role="A")
            require(status == 200, "Restored file was not readable over HTTPS")
            with psycopg.connect(**owner) as conn:
                digest, size = conn.execute(
                    "SELECT sha256,size FROM vault_privatefile WHERE id=%s", (stage.SAMPLE,)
                ).fetchone()
                require(sha256(data).hexdigest() == digest and len(data) == size, "Restore digest mismatch")
                if expected is not None:
                    original, job_id, accounts = expected
                    restored = {row[0] for row in conn.execute("SELECT id FROM accounts_account")}
                    require(restored == set(accounts), "Account identity changed on restore")
                    require(conn.execute("SELECT status,phone FROM accounts_account WHERE id=%s", (accounts[2],))
                            .fetchone() == ("closed", None), "Deleted account restored")
                    require(conn.execute("SELECT count(*) FROM vault_privatefile WHERE owner_id<>%s",
                                         (stage.OWNER,)).fetchone() == (0,), "Archived athlete media")
                    require(conn.execute("SELECT upload FROM accounts_privacydecision WHERE account_id=%s "
                                         "ORDER BY revision DESC LIMIT 1", (accounts[0],)).fetchone() == (False,),
                            "Withdrawn permission restored")
                    require(conn.execute("SELECT account_id,age,revision FROM accounts_fitnessprofile").fetchall()
                            == [(accounts[0], 36, 1)], "Fitness profile changed on restore")
                    print("PASS A15 HTTPS write, isolation and restored profile linked to its owner")
                    require(conn.execute("""
                        SELECT (SELECT count(*) FROM accounts_staffmember),
                               (SELECT count(*) FROM accounts_staffaudit WHERE action='staff.change'),
                               (SELECT count(*) FROM accounts_staffsession),
                               (SELECT count(*) FROM accounts_staffcredential)
                    """).fetchone() == (7, 1, 0, 0), "Staff restoration mixed credentials and history")
                    print("PASS A16 restored staff grants and audit without credentials or sessions")
                    row = conn.execute("""
                        SELECT a.training, a.status, a.settings_revision, a.status_revision, r.status, r.reporter_id,
                               r.resolved_by_id IS NOT NULL
                        FROM accounts_account a JOIN accounts_violationreport r ON r.subject_id=a.id WHERE a.id=%s
                    """, (accounts[1],)).fetchone()
                    require(row == (True, "suspended", 1, 2, "dismissed", accounts[0], True),
                            "Restored preferences, report or suspension changed")
                    require(conn.execute("SELECT count(*) FROM accounts_staffaudit WHERE target_type IN "
                                         "('account','report')").fetchone() == (2,), "Missing moderation history")
                    print("PASS A17 restored preferences, suspended account, decision and audit")
                    temporary = conn.execute("""
                        SELECT (SELECT count(*) FROM accounts_session), (SELECT count(*) FROM accounts_challenge),
                               (SELECT count(*) FROM accounts_ratewindow)
                    """).fetchone()
                    require(temporary == (0, 0, 0), "Restored transient authentication state")
                    print("PASS A14 accounts restored without live sessions, OTPs or rate windows")
                    require(data == original, "Restored content differs from original")
                    result = conn.execute(
                        "SELECT result FROM jobs_probereceipt WHERE job_id=%s", (job_id,)
                    ).fetchone()
                    require(result == (144,), "Restored PostgreSQL receipt differs")
                    denied(session, f"/api/v1/files/{stage.SECOND}/link/", "A")
            print("PASS clean restore, matching database metadata and authorized HTTPS download")


def check_release_cleanup():
    with TemporaryDirectory(prefix="rokan-lock-") as tmp:
        package = Path(tmp) / "rokan.pyz"
        with package.open("xb") as held:
            # Simulate the child releasing the Windows file handle after the first attempt.
            with patch.object(stage.time, "sleep", side_effect=lambda _: held.close()):
                stage.remove_package(package)
        require(not package.exists(), "Temporary release was not removed after unlocking")


def check():
    with TemporaryDirectory(prefix="rokan-guard-") as directory, patch.object(stage, "GUARD", Path(directory) / "guard"):
        _check()


def _check():
    destination = stage.backup_destination(stage.DESTINATION)
    check_release_cleanup()
    for invalid in (Path("relative"), stage.local.ROOT / "backup", stage.STAGE / "backup", stage.STAGE.parent):
        try:
            stage.backup_destination(invalid)
        except ValueError:
            continue
        raise AssertionError("Unsafe backup directory was accepted")
    destination.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="rokan-offline-", dir=destination) as separate:
        with TemporaryDirectory(prefix="rokan-stage-check-") as tmp:
            root = Path(tmp)
            with stage.profile(root, short_links=True) as (session, owner, env, _):
                original = exercise_access(session, owner, root)
                accounts, deleting = exercise_accounts(session, owner, root, env)
                exercise_staff(session, owner, env)
                reader = stage.connection(session["port"], "backup", session["reader"])
                with psycopg.connect(**reader) as conn:
                    grants = conn.execute("""
                        SELECT has_table_privilege('vault_privatefile', 'SELECT'),
                               has_table_privilege('vault_privatefile', 'UPDATE'),
                               has_table_privilege('vault_privatefile', 'DELETE')
                    """).fetchone()
                    require(grants == (True, False, False), "Backup role can change private files")
                    require(conn.execute("SELECT has_table_privilege('accounts_session', 'SELECT'), "
                                         "has_table_privilege('accounts_challenge', 'SELECT')").fetchone()
                            == (False, False), "Backup role can read authentication secrets")

                output = subprocess.check_output(
                    [sys.executable, stage.PACKAGE, "submitprobe", str(uuid4()), "12"], env=env, timeout=90
                )
                job_id = json.loads(output)["data"]["job_id"]
                with psycopg.connect(**owner, autocommit=True) as conn:
                    until = time.monotonic() + 60
                    while not conn.execute("SELECT 1 FROM jobs_probereceipt WHERE job_id=%s", (job_id,)).fetchone():
                        require(time.monotonic() < until, "Worker failed to write the sample result")
                        time.sleep(0.25)

                try:
                    stage.snapshot(root, session, root / "unsafe")
                except ValueError:
                    pass
                else:
                    raise AssertionError("Backup location overlaps live storage")
                stale = stage.snapshot(root, session, Path(separate))
                exercise_deletion(session, owner, root, env, accounts[2], deleting)
                archive = stage.snapshot(root, session, Path(separate))
                sealed = archive.read_bytes()
                require(original not in sealed, "Raw private content present in backup")
                try:
                    backup.protect(sealed[:-10], decrypt=True)
                except ValueError:
                    pass
                else:
                    raise AssertionError("Truncated snapshot accepted")
                print("PASS worker receipt, read-only backup identity, separate encrypted snapshot and integrity")
        require(not root.exists(), "Source profile still present at restore time")
        # Use the same clean destination twice. The second restore also proves the first rolled back.
        restore = backup.restore

        def verify_both(dsn, media, fresh, guard):
            try:
                restore(dsn, media, stale, guard)
            except ValueError as exc:
                require("predates" in str(exc), "Stale archive failed for an unrelated reason")
            else:
                raise AssertionError("Pre-deletion archive accepted")
            require(not media.exists(), "A rejected archive materialized private files")
            print("PASS A18 pre-deletion recovery refused before serving any requests")
            restore(dsn, media, fresh, guard)

        with patch.object(backup, "restore", verify_both):
            check_restored(archive, expected=(original, job_id, accounts))
        print("PASS original profile removed, job result 144, media bytes and revocation restored")
