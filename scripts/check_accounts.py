"""End-to-end A14 checks against the disposable PostgreSQL/Redis pair only."""

import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import patch
from uuid import UUID, uuid4

from django.db import IntegrityError, connections, transaction
from django.test import Client
from django.utils import timezone

from accounts import delivery
from accounts.models import Account, Challenge, Session
from accounts.policy import ATTEMPTS, CODE_LIFETIME, RESEND_AFTER, SESSION_LIFETIME
from accounts.service import verify
from check_data import require

SEND = "/api/v1/auth/challenges/"
VERIFY = "/api/v1/auth/verify/"
SESSIONS = "/api/v1/auth/sessions/"
ME = "/api/v1/me/"
LOGOUT = "/api/v1/auth/logout/"


def request(path, body=None, *, token=None, peer="127.0.0.1", expected=200, **extra):
    client = Client(enforce_csrf_checks=True, HTTP_HOST="127.0.0.1", REMOTE_ADDR=peer)
    if token:
        extra["HTTP_AUTHORIZATION"] = "Bearer " + token
    if body is None:
        response = client.get(path, secure=True, **extra)
    else:
        response = client.post(path, body, content_type="application/json", secure=True, **extra)
    if expected is not None:
        require(response.status_code == expected, f"{path} expected {expected}, got {response.status_code}")
    content = response.json()
    require("no-store" in response.headers["Cache-Control"], "Auth response allowed caching")
    require(content["request_id"] == response.headers["X-Request-ID"], "Missing auth request ID")
    if response.status_code == 429:
        require(int(response.headers["Retry-After"]) > 0, "Missing wait time")
    return response.status_code, content.get("data", content.get("error"))


def begin(phone, purpose, **kw):
    _, receipt = request(SEND, {"phone": phone, "purpose": purpose}, expected=202, **kw)
    require(set(receipt) == {"challenge_id", "expires_at", "resend_after"}, "Challenge leaked extra data")
    identity = UUID(receipt["challenge_id"])
    code = delivery.take_local_code(identity)
    require(code and len(code) == 6 and delivery.take_local_code(identity) is None, "Inbox read twice")
    row = Challenge.objects.get(challenge_id=identity)
    require(row.delivered_at and len(row.code_digest) == 64 and not row.consumed_at, "Delivery not confirmed")
    return {"phone": phone, "code": code, "challenge_id": str(identity), "client": "web"}


def race(send):
    barrier = Barrier(3, timeout=30)

    def contender(index):
        try:
            barrier.wait()
            return send(index)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(contender, range(3)))


def verify_profile(web, mobile, stranger):
    read = "/api/v1/me/fitness/"
    save = read + "save/"
    empty = {"revision": 0, "profile": None, "photo_png": None}
    request(read, expected=401)
    require(request(read, token=web)[1] == empty, "New profile was not empty")
    values = {"age": 28, "height_cm": 175, "weight_kg": "70.5", "experience_months": 7,
              "goal": "strength", "level": "beginner", "days": ["sat", "mon"],
              "location": "gym", "equipment": ["dumbbell", "band"]}
    change = {"revision": 0, "profile": values, "photo": base64.b64encode(bytes(range(256)) * 400).decode()}
    request(save, change, expected=401)
    request(save, {**change, "account": "other"}, token=web, expected=400)
    request(save, {**change, "photo": "a" * 150000}, token=web, expected=400)
    invalid = request(save, {**change, "profile": {**values, "age": 0}}, token=web, expected=400)[1]
    require("age" in invalid["fields"], "Missing validation details")
    first = request(save, change, token=web)[1]
    require(first["profile"] == values and first["revision"] == 1 and first["photo_png"].startswith("iVBOR"),
            "Profile save lost values")
    require(request(save, change, token=web)[1] == first, "Retry changed revision")
    require(request(read, token=mobile)[1] == first, "Android could not see web changes")
    require(request(read, token=stranger)[1] == empty, "Another account saw the profile")
    contenders = race(lambda i: request(save, {
        "revision": 1, "profile": {**values, "age": 29 + i}, "photo": "keep",
    }, token=mobile if i else web, expected=None))
    require(sorted(s for s, _ in contenders) == [200, 409, 409], "Lost concurrent edit")
    winner = next(data for status, data in contenders if status == 200)
    require(request(read, token=web)[1] == winner and winner["photo_png"] == first["photo_png"],
            "Reading winner or keeping photo failed")
    update = {"revision": 2, "profile": {**values, "location": "home", "equipment": []}, "photo": None}
    final = request(save, update, token=mobile)[1]
    require(final["revision"] == 3 and final["photo_png"] is None and final["profile"] == update["profile"]
            and request(read, token=web)[1] == final, "Android update or photo removal lost")
    print("PASS A15 shared profile, photo, account isolation, input bounds, retries and concurrent conflicts")


def verify_accounts():
    phone = "09000000001"
    now = timezone.now()
    with patch("accounts.service.timezone.now", return_value=now):
        registration = begin(phone, "register")
        request(SEND, {"phone": "+989000000001", "purpose": "login"}, peer="127.0.0.2", expected=429)
        require(not Account.objects.exists(), "A request alone created an account")
        attempts = race(lambda i: request(VERIFY, registration, expected=None, peer=f"127.0.0.{i+1}"))
        require(sorted(status for status, _ in attempts) == [200, 400, 400], "Concurrent code reuse")
        first = next(data for status, data in attempts if status == 200)
        token = first["access_token"]
        request(VERIFY, registration, expected=400)
        require(Account.objects.count() == Session.objects.count() == 1, "Duplicate account/session")
        require(Session.objects.get().token_digest != token and not Challenge.objects.get().code_digest,
                "Bearer token or consumed digest retained")
        require(request(ME, token=token)[1] == first["account"], "Account read mismatch")
        request(ME, expected=401, HTTP_X_USER_ID=first["account"]["id"])
        request(ME, expected=401, HTTP_COOKIE="session=" + token)
        request(ME, token=token + "x", expected=401)
        request(ME, expected=401, **{"rokan.actor": UUID(first["account"]["id"])})
        print("PASS A14 simultaneous verification creates one account and one session; no header/cookie identity")

        other = request(VERIFY, begin("09000000002", "register"))[1]
        other_token = other["access_token"]
        target = SESSIONS + other["session"]["id"] + "/revoke/"
        unknown = SESSIONS + str(uuid4()) + "/revoke/"
        require(request(target, {}, token=token, expected=404)[1] ==
                request(unknown, {}, token=token, expected=404)[1], "Foreign session disclosed")
        require(request(ME, token=other_token, HTTP_X_USER_ID=first["account"]["id"])[1] == other["account"],
                "Forged account ID trusted")
        require(len(request(SESSIONS, token=token)[1]) == 1, "Session list crossed account boundary")
        request(VERIFY, begin("09000000003", "recovery"), expected=400)
        request(VERIFY, begin("09000000004", "login"), expected=400)
        require(Account.objects.count() == 2, "Login or recovery created a new account")

    with patch("accounts.service.timezone.now", return_value=now + RESEND_AFTER):
        login = begin(phone, "login")
        request(VERIFY, {**login, "phone": "09000000002"}, expected=400)
        second = request(VERIFY, {**login, "client": "android"})[1]
        mobile = second["access_token"]
        sessions = request(SESSIONS, token=mobile)[1]
        verify_profile(token, mobile, other_token)
        require(second["account"] == first["account"] and len(sessions) == 2, "Cross-client identity mismatch")
        require([s["client"] for s in sessions if s["current"]] == ["android"], "Current session incorrect")
        require(all("token_digest" not in s and "access_token" not in s for s in sessions), "Secret in list")
        target = SESSIONS + first["session"]["id"] + "/revoke/"
        request(target, {}, token=mobile)
        request(target, {}, token=mobile)
        request(ME, token=token, expected=401)
        request(ME, token=mobile)

    with patch("accounts.service.timezone.now", return_value=now + 2 * RESEND_AFTER):
        third = request(VERIFY, begin(phone, "login"))[1]["access_token"]
    with patch("accounts.service.timezone.now", return_value=now + 3 * RESEND_AFTER):
        recover = begin(phone, "recovery")
        recovered = request(VERIFY, recover)[1]
        require(recovered["account"] == first["account"], "Recovery changed identity")
        request(VERIFY, recover, expected=400)
        for previous in (token, mobile, third):
            request(ME, token=previous, expected=401)
        request(ME, token=other_token)
        request(LOGOUT, {}, token=recovered["access_token"])
        request(ME, token=recovered["access_token"], expected=401)
    with patch("accounts.service.timezone.now", return_value=now + 4 * RESEND_AFTER):
        request(VERIFY, begin(phone, "register"), expected=400)
        require(Account.objects.count() == 2, "Duplicate registration")
    with patch("accounts.service.timezone.now", return_value=now + 5 * RESEND_AFTER):
        request(SEND, {"phone": phone, "purpose": "login"}, expected=429, peer="127.0.0.8")
    with patch("accounts.service.timezone.now", return_value=now + SESSION_LIFETIME):
        request(ME, token=other_token, expected=401)
    print("PASS A14 login, isolation, revocation, recovery across clients, logout and session expiry")

    pending = begin("09000000005", "register")
    stamp = Challenge.objects.get(challenge_id=pending["challenge_id"]).issued_at
    with patch("accounts.service.timezone.now", return_value=stamp + CODE_LIFETIME):
        request(VERIFY, pending, expected=400)
    pending = begin("09000000006", "register")
    wrong = f"{(int(pending['code']) + 1) % 1_000_000:06d}"
    for i in range(ATTEMPTS):
        request(VERIFY, {**pending, "code": wrong}, expected=400, peer=f"127.0.1.{i+1}")
    require(request(VERIFY, pending, expected=429)[1]["code"] == "code_exhausted", "Spent code not locked")
    require(Challenge.objects.get(challenge_id=pending["challenge_id"]).attempts == ATTEMPTS, "Attempt counter")
    superseded = begin("09000000007", "register")
    with patch("accounts.service.timezone.now", return_value=timezone.now() + RESEND_AFTER):
        replacement = begin("09000000007", "register")
        request(VERIFY, superseded, expected=400)
        request(VERIFY, replacement)

    payload = {"phone": "09000000008", "purpose": "register"}
    sends = race(lambda i: request(SEND, payload, expected=None, peer=f"127.0.2.{i+1}"))
    require(sorted(status for status, _ in sends) == [202, 429, 429], "Concurrent duplicate delivery")
    for i in range(20):
        request(SEND, {"phone": f"090000000{30+i}", "purpose": "login"}, expected=202,
                peer="127.0.3.1", HTTP_X_FORWARDED_FOR=f"192.0.2.{i+1}")
    limited = {"phone": "09000000050", "purpose": "register"}
    request(SEND, limited, expected=429, peer="127.0.3.1")
    request(SEND, limited, expected=202, peer="127.0.3.2")
    denied = {"phone": "09120000000", "purpose": "register"}
    request(SEND, denied, expected=503, peer="127.0.3.3")
    print("PASS A14 OTP expiry, resend replacement, 5 mistakes, separate IP/phone limits and simultaneous sends")

    proof = begin("09000000009", "register")
    with patch.object(Session.objects, "create", side_effect=RuntimeError("test rollback")):
        try:
            verify(proof["phone"], UUID(proof["challenge_id"]), proof["code"], "web", "127.0.0.1")
        except RuntimeError as error:
            require(str(error) == "test rollback", "Unexpected failure")
        else:
            raise AssertionError("Session failure was not simulated")
    require(not Account.objects.filter(phone=proof["phone"]).exists(), "Partial registration survived")
    request(VERIFY, proof)
    try:
        with transaction.atomic():
            Account.objects.create(phone=phone)
    except IntegrityError:
        pass
    else:
        raise AssertionError("Database allowed duplicate phone")
    Account.objects.filter(phone="09000000002").update(status="suspended")
    request(ME, token=other_token, expected=401)
    with patch("accounts.service.timezone.now", return_value=timezone.now() + RESEND_AFTER):
        request(VERIFY, begin("09000000002", "recovery"), expected=400)
    print("PASS A14 database uniqueness, rollback of code consumption and registration, suspended account denied")


def verify_delivery_outage():
    request(SEND, {"phone": "09000000010", "purpose": "register"}, expected=503, peer="127.0.4.1")
    require(Challenge.objects.filter(delivered_at__isnull=True).exists(), "Lost pending delivery receipt")
    print("PASS A14 offline SMS simulator fails closed")
