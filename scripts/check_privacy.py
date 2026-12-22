"""A18. Disposable accounts, real role grants, OTP, contention and a recoverable disk error."""

import base64
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import UUID, uuid4

import psycopg
from django.test import override_settings

from accounts import delivery, privacy
from accounts.models import Account, FitnessProfile, PrivacyDecision, Session, ViolationReport
from check_accounts import ME, VERIFY, begin, race, request
from check_data import require
from vault import retention
from vault.models import PrivateFile

READ = ME + "privacy/"
SAVE = READ + "save/"
ASK = ME + "deletion/challenge/"
CLOSE = ME + "deletion/confirm/"


def verify_privacy(owner, support, outsider):
    phone, peer = "09000000070", "127.0.18.1"
    with patch("accounts.service.RESEND_AFTER", timedelta(0)):
        first = request(VERIFY, begin(phone, "register", peer=peer), peer=peer)[1]
        account, web = UUID(first["account"]["id"]), first["access_token"]
        mobile = request(VERIFY, {**begin(phone, "login", peer=peer), "client": "android"}, peer=peer)[1]["access_token"]
        pending = begin(phone, "recovery", peer=peer)
        other = request(VERIFY, begin("09000000071", "register", peer=peer), peer=peer)[1]["access_token"]

    request(READ, expected=401)
    initial = request(READ, token=web)[1]
    require(initial["revision"] == 0 and initial["retention_hours"] == 24 and not any(initial["choices"].values()),
            "Consent not opt-in")
    change = {"policy": 1, "revision": 0, "choice": "camera", "enabled": True}
    for invalid in ({"enabled": 1}, {"choice": "training"}, {"policy": True}, {"account": str(account)}):
        request(SAVE, {**change, **invalid}, token=web, expected=400)
    same = race(lambda _: request(SAVE, change, token=web)[1])
    require(same[0] == same[1] == same[2] and same[0]["revision"] == 1, "Consent replay differed")
    request(SAVE, {**change, "choice": "reuse"}, token=mobile, expected=409)
    require(request(READ, token=other)[1] == initial, "Media rights crossed accounts")
    require(request(READ, token=mobile)[1] == same[0], "Consent did not sync")

    def decide(key, enabled=True):
        before = request(READ, token=mobile)[1]
        body = {**change, "revision": before["revision"], "choice": key, "enabled": enabled}
        data = request(SAVE, body, token=web)[1]
        require(data["choices"] == {**before["choices"], key: enabled}, "Unrequested choice changed")
        return data["revision"]

    decide("reuse")
    revision = decide("upload")
    require(not privacy.allowed(account, "reuse", revision), "Missing storage decision ignored")
    revision = decide("storage")
    require(privacy.allowed(account, "reuse", revision), "Recorded purpose inactive")
    decide("reuse", False)
    decide("reuse")
    require(not privacy.allowed(account, "reuse", revision), "Stale processing lease resumed")
    revision = decide("camera", False)
    require(not privacy.allowed(account, "camera", revision), "Withdrawn camera active")
    print("PASS A18 separate consent records, retries, stale device, isolated users and stopped processing")

    values = {"age": 28, "height_cm": 175, "weight_kg": "70.5", "experience_months": 7,
              "goal": "strength", "level": "beginner", "days": ["sat"], "location": "gym", "equipment": ["band"]}
    request(ME + "fitness/save/", {"revision": 0, "profile": values,
            "photo": base64.b64encode(bytes(range(256)) * 400).decode()}, token=web)
    public = request(ME + "settings/", token=web)[1]["public_code"]
    request(ME + "reports/create/", {"public_code": public, "category": "other", "description": "متن خصوصی گزارش"},
            token=other, HTTP_IDEMPOTENCY_KEY=str(uuid4()))
    with TemporaryDirectory() as tmp, override_settings(PRIVATE_FILE_ROOT=tmp):
        def seed(age=0):
            file_id = uuid4()
            with psycopg.connect(**owner) as conn:
                conn.execute("INSERT INTO vault_privatefile(id, owner_id, size, sha256, created_at) "
                             "VALUES (%s, %s, 4, %s, now() - %s)",
                             (file_id, account, sha256(b"test").hexdigest(), timedelta(hours=age)))
            path = Path(tmp) / file_id.hex
            path.write_bytes(b"test")
            return file_id, path

        expired, old = seed(25)
        live, recent = seed()
        request(f"/api/v1/files/{expired}/link/", token=web, expected=404)
        request(f"/api/v1/files/{live}/link/", token=web)
        retention.purge()
        require(not old.exists() and recent.exists(), "Retention boundary error")
        decide("storage", False)
        require(not recent.exists(), "Withdrawal left a file")
        decide("storage")
        request(f"/api/v1/files/{live}/link/", token=web, expected=404)
        decide("upload", False)
        unapproved, stray = seed()
        request(f"/api/v1/files/{unapproved}/link/", token=web, expected=404)
        decide("upload")
        request(f"/api/v1/files/{unapproved}/link/", token=web, expected=404)
        retention.purge()
        require(not stray.exists(), "A new grant resurrected a pre-consent file")
        stale, locked = seed()
        identifier = request(ASK, {}, token=web, expected=202)[1]["challenge_id"]
        code = delivery.take_local_code(UUID(identifier))
        proof = {"challenge_id": identifier, "code": code, "confirm": True}
        request(CLOSE, {**proof, "confirm": False}, token=web, expected=400)
        request(CLOSE, proof, token=mobile, expected=400)
        request(CLOSE, {**proof, "code": str((int(code) + 1) % 1000000).zfill(6)}, token=web, expected=400)
        request(VERIFY, {**pending, "challenge_id": identifier, "code": code}, peer=peer, expected=400)
        with patch("accounts.privacy._guard", side_effect=OSError):
            request(CLOSE, proof, token=web, expected=503)
        require(request(ME, token=mobile)[1]["status"] == "active" and locked.exists()
                and FitnessProfile.objects.filter(pk=account).exists(), "Premature or partial closure")
        with patch.object(Path, "unlink", side_effect=PermissionError):
            receipt = request(CLOSE, proof, token=web)[1]
        require(receipt["pending_files"] == 1 and locked.exists(), "Physical failure was hidden")
        request(CLOSE, proof, token=web, expected=401)
        request(VERIFY, pending, peer=peer, expected=400)
        for token in (web, mobile):
            request(ME, token=token, expected=401)
            request(f"/api/v1/files/{stale}/link/", token=token, expected=404)
        require(not Session.objects.filter(account_id=account, revoked_at__isnull=True).exists(), "Session retained")
        require(not FitnessProfile.objects.filter(pk=account).exists(), "Profile or photo retained")
        require(Account.objects.filter(pk=account, status="closed", phone=None).exclude(public_code=public).exists(),
                "Identifiers retained")
        require(not ViolationReport.objects.filter(subject_id=account, description__contains="خصوصی").exists(),
                "Report leaked free text")
        require(PrivacyDecision.objects.filter(account_id=account, closed=True).count() == 1, "Duplicate closure")
        detail = f"/api/v1/admin/accounts/{account}/"
        request(detail, token=outsider, expected=403)
        require(request(detail, token=support)[1]["deletion"] == receipt, "Cannot track closure")
        found = request("/api/v1/admin/accounts/", {"page": 1, "query": receipt["id"], "status": "closed"},
                        token=support)[1]["items"]
        require(len(found) == 1 and found[0]["id"] == str(account) and found[0]["phone_suffix"] is None,
                "Receipt search disclosed a phone or missed the closed account")
        retention.purge()
        retention.purge()
        require(not locked.exists() and PrivateFile.objects.get(pk=stale).purged_at
                and request(detail, token=support)[1]["deletion"]["pending_files"] == 0, "Purge retry failed")
        with patch("accounts.service.RESEND_AFTER", timedelta(0)):
            new = request(VERIFY, begin(phone, "register", peer=peer), peer=peer)[1]
        require(UUID(new["account"]["id"]) != account and request(READ, token=new["access_token"])[1] == initial,
                "Re-registration resurrected data")
        print("PASS A18 expiry, OTP isolation, cancel, rollback, profile erasure, masked report, purge retry and new ID")
