"""Fixtures and assertions solely for throwaway PostgreSQL and HTTPS profiles."""

from datetime import timedelta
import secrets
from unittest.mock import patch
from uuid import UUID, uuid4

import psycopg
from django.contrib.auth.hashers import PBKDF2PasswordHasher


def fixtures(owner):
    password = secrets.token_urlsafe(24)
    hasher = PBKDF2PasswordHasher()
    digest = hasher.encode(password, hasher.salt())
    ids = {}
    with psycopg.connect(**owner) as conn:
        for index, role in enumerate(("system", "editor", "finance", "coach", "competition", "support", "shop")):
            key, phone = uuid4(), f"090000000{80 + index}"
            scope = "boxing" if role == "editor" else "all"
            conn.execute("INSERT INTO accounts_staffmember(id,phone,display_name,role,scope,revision) "
                         "VALUES (%s,%s,%s,%s,%s,1)", (key, phone, "آزمون " + role, role, scope))
            conn.execute("INSERT INTO accounts_staffcredential(member_id,password_hash) VALUES (%s,%s)", (key, digest))
            ids[role] = (str(key), phone)
    return ids, password


def verify_staff(owner):
    from django.db import DatabaseError, connection, transaction
    from django.utils import timezone
    from accounts import delivery
    from accounts.models import StaffAudit, StaffMember, StaffSession
    from check_accounts import request, begin, race, VERIFY
    from check_data import require
    from contracts.samples import LESSONS

    staff, password = fixtures(owner)
    base = "/api/v1/staff/"
    directory = base + "directory/"
    audit = base + "audit/"
    me = base + "me/"
    change = base + "access/" + staff["editor"][0] + "/"
    filters = {"page": 1, "query": ""}

    def start(role):
        phone = staff[role][1]
        receipt = request(base + "challenges/", {"phone": phone, "password": password}, expected=202)[1]
        require(set(receipt) == {"challenge_id", "expires_at", "resend_after"}, "Challenge leaked identity")
        code = delivery.take_local_code(UUID(receipt["challenge_id"]))
        return {"phone": phone, "challenge_id": receipt["challenge_id"], "code": code}

    request(me, expected=401)
    request(base + "challenges/", {"phone": staff["system"][1], "password": "no"}, expected=400)
    admin_code = start("system")
    request(base + "verify/", {**admin_code, "code": "000000" if admin_code["code"] != "000000" else "111111"},
            expected=400)
    require(not StaffSession.objects.exists(), "A single factor granted access")
    request(VERIFY, {**admin_code, "client": "web"}, expected=400)
    results = race(lambda _: request(base + "verify/", admin_code, expected=None))
    require(sorted(s for s, _ in results) == [200, 400, 400], "Staff OTP accepted more than once")
    root = next(r["access_token"] for status, r in results if status == 200)
    athlete = request(VERIFY, begin(staff["system"][1], "register"))[1]["access_token"]
    request(me, token=athlete, expected=401)
    request("/api/v1/me/", token=root, expected=401)
    editor = request(base + "verify/", start("editor"))[1]["access_token"]
    request(directory, filters, token=editor, expected=403)
    request(audit, filters, token=editor, expected=403)
    request(audit, {**filters, "page": True}, token=root, expected=400)
    rows = request(directory, filters, token=root)[1]["items"]
    require(len(rows) == 7 and all("phone" not in r and "password_hash" not in r for r in rows),
            "Directory leaked credentials")
    require([r["sport"] for r in request(base + "lessons/", token=editor)[1]] == ["boxing"], "Scope ignored")
    for item in LESSONS:
        request(base + "lessons/" + item["id"] + "/", token=editor, expected=200 if item["sport"] == "boxing" else 404)
    print("PASS A16 independent login, OTP concurrency, athlete separation, scoped resources and directory")

    body = {"action": "change", "role": "coach", "scope": "mma", "revision": 1, "reason": "تغییر گروه مربی"}
    request(change, body, token=editor, expected=403)
    request(change, body, token=root, expected=400)
    request(change, {**body, "reason": " "}, token=root, HTTP_IDEMPOTENCY_KEY=str(uuid4()), expected=400)
    request(change, {**body, "role": "system"}, token=root, HTTP_IDEMPOTENCY_KEY=str(uuid4()), expected=400)
    request(base + "access/" + staff["system"][0] + "/", body, token=root,
            HTTP_IDEMPOTENCY_KEY=str(uuid4()), expected=403)
    marker = str(uuid4())
    retry_key = str(uuid4())
    with patch("accounts.staff.record", side_effect=RuntimeError("test rollback")):
        try:
            request(change, body, token=root, HTTP_IDEMPOTENCY_KEY=retry_key)
        except RuntimeError as err:
            require(str(err) == "test rollback", "Unexpected rollback failure")
        else:
            raise AssertionError("Missing audit allowed a write")
    request(me, token=editor)
    result = request(change, body, token=root, HTTP_X_REQUEST_ID=marker, HTTP_IDEMPOTENCY_KEY=retry_key)[1]
    require(request(change, body, token=root, HTTP_IDEMPOTENCY_KEY=retry_key)[1] == result,
            "Retry changed access twice")
    request(change, {**body, "scope": "all"}, token=root, HTTP_IDEMPOTENCY_KEY=retry_key, expected=409)
    request(me, token=editor, expected=401)
    entry = request(audit, {**filters, "query": marker}, token=root)[1]["items"]
    require(len(entry) == 1 and entry[0]["before"]["role"] == "editor" and entry[0]["after"]["role"] == "coach"
            and entry[0]["actor_id"] == staff["system"][0] and entry[0]["target_id"] == staff["editor"][0]
            and entry[0]["reason"] == body["reason"] and entry[0]["occurred_at"], "Incomplete audit")
    outcomes = race(lambda n: request(change, {**body, "revision": 2, "scope": ("all", "boxing", "bodybuilding")[n]},
                                      token=root, HTTP_IDEMPOTENCY_KEY=str(uuid4()), expected=None)[0])
    require(sorted(outcomes) == [200, 409, 409], "Concurrent role updates were not serialized")
    for sql in ("UPDATE accounts_staffaudit SET reason='rewritten'", "DELETE FROM accounts_staffaudit"):
        try:
            with transaction.atomic(), connection.cursor() as cur:
                cur.execute(sql)
        except DatabaseError as exc:
            require(getattr(exc.__cause__, "sqlstate", None) == "42501", "Expected privilege denial")
        else:
            raise AssertionError("Audit was mutable")
    require(StaffAudit.objects.filter(action="staff.change").count() == 2, "Wrong audit event count")
    print("PASS A16 audit before/after, role revocation, retries, atomic rollback, append-only grants and races")

    pending = start("support")
    request(base + "access/" + staff["support"][0] + "/", {
        **body, "role": "support", "scope": "all", "action": "revoke",
    }, token=root, HTTP_IDEMPOTENCY_KEY=str(uuid4()))
    request(base + "verify/", pending, expected=400)
    stale = start("finance")
    with patch("accounts.service.timezone.now", return_value=timezone.now() + timedelta(minutes=3)):
        request(base + "verify/", stale, expected=400)
    with patch("accounts.service.timezone.now", return_value=timezone.now() + timedelta(minutes=31)):
        request(me, token=root, expected=401)
    from check_members import verify_members
    support = request(base + "verify/", start("support"))[1]["access_token"]
    coach = request(base + "verify/", start("coach"))[1]["access_token"]
    verify_members(root, support, coach)
    from check_privacy import verify_privacy
    verify_privacy(owner, support, coach)
    request(base + "logout/", {}, token=root)
    request(me, token=root, expected=401)
    require(StaffMember.objects.filter(role="system").count() == 1, "System operator lost")
    print("PASS A16 expired code/session, pending code invalidated and logout")
