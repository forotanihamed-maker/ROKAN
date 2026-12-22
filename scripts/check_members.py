"""A17 integration checks for disposable local data only."""

from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from accounts.models import Account, Session, StaffAudit, ViolationReport
from check_accounts import ME, VERIFY, begin, race, request
from check_data import require


def verify_members(root, support, outsider):
    admin, reports = "/api/v1/admin/accounts/", "/api/v1/admin/reports/"
    settings, save = ME + "settings/", ME + "settings/save/"
    sent, create = ME + "reports/", ME + "reports/create/"
    peer = "127.0.17.1"

    def login(number, purpose="register", client="web"):
        data = {**begin(number, purpose, peer=peer), "client": client}
        return request(VERIFY, data, peer=peer)[1]["access_token"]

    phone = "09000000060"
    web, other = login(phone), login("09000000061")
    with patch("accounts.service.RESEND_AFTER", timedelta(0)):
        mobile = login(phone, "login", "android")
        pending = begin(phone, "recovery", peer=peer)
    target = request(ME, token=web)[1]["id"]
    detail = admin + target + "/"
    change = detail + "status/"
    opts = request(settings, token=web)[1]
    require(not any(opts["options"].values()) and opts["public_code"] != target, "Unsafe defaults")
    code = opts.pop("public_code")
    save_data = {**opts, "display_name": "آزمون ورزشکار", "options": {**opts["options"], "training": True}}
    request(save, {**save_data, "account_id": target}, token=other, expected=400)
    request(save, {**save_data, "options": {**save_data["options"], "training": 1}}, token=web, expected=400)
    fresh = request(save, save_data, token=mobile)[1]
    require(fresh == request(save, save_data, token=mobile)[1] == request(settings, token=web)[1],
            "Two devices diverged")
    request(save, {**save_data, "display_name": "بازنویسی"}, token=web, expected=409)
    require(not request(settings, token=other)[1]["options"]["training"], "Preferences crossed accounts")
    request(settings, token=root, expected=401)
    for index in range(17):
        Account.objects.create(phone=f"090000001{index:02}", display_name="آزمون صفحه")
    filters = {"page": 1, "query": "آزمون صفحه", "status": "active"}
    request(admin, filters, token=web, expected=401)
    request(admin, filters, token=outsider, expected=403)
    request(detail, token=outsider, expected=403)
    request(admin, {**filters, "page": True}, token=root, expected=400)
    one = request(admin, filters, token=support)[1]
    two = request(admin, {**filters, "page": 2}, token=support)[1]
    require(one["has_more"] and not two["has_more"] and len(one["items"]) == 15
            and len({r["id"] for r in one["items"] + two["items"]}) == 17, "Unstable pagination")
    for term in (code, target, "۰۹۰۰۰۰۰۰۰۶۰", "آزمون ورزشکار"):
        found = request(admin, {**filters, "query": term}, token=support)[1]["items"]
        require(len(found) == 1 and found[0]["id"] == target and "phone" not in found[0], "Unsafe directory")
    info = request(detail, token=support)[1]
    require(len(info["sessions"]) == 2 and all(r["active"] for r in info["sessions"]) and
            not {"photo", "options", "profile", "phone", "token_digest"}.intersection(info), "Private data leaked")
    print("PASS A17 active sessions, least privilege, page boundaries, Persian lookup and private two-device settings")

    report = {"public_code": code, "category": "abuse", "description": "نمونه گزارش آزمایشی"}
    once = {"HTTP_IDEMPOTENCY_KEY": str(uuid4())}
    request(create, report, token=web, expected=400, **once)
    request(create, report, token=other, expected=400)
    results = race(lambda _: request(create, report, token=other, **once)[1]["id"])
    require(len(set(results)) == 1 and ViolationReport.objects.count() == 1, "Report replay duplicated")
    request(create, report, token=other, expected=409, HTTP_IDEMPOTENCY_KEY=str(uuid4()))
    request(create, {**report, "category": "spam"}, token=other, expected=409, **once)
    require(not request(sent, token=web)[1]["items"] and request(sent, token=other)[1]["items"][0]["name"] is None,
            "Reporter or private name leaked")
    public = {**save_data, "revision": 1, "options": {**save_data["options"], "show_name": True}}
    request(save, public, token=web)
    require(request(sent, token=other)[1]["items"][0]["name"] == public["display_name"], "Public label missing")
    request(save, {**save_data, "revision": 2}, token=mobile)
    inbox = {**filters, "query": results[0], "status": "open"}
    request(reports, inbox, token=outsider, expected=403)
    item = request(reports, inbox, token=support)[1]["items"][0]
    require(item["subject"]["id"] == target and "reporter" not in item, "Wrong subject or witness disclosure")
    resolve = reports + results[0] + "/resolve/"
    ruling = {"status": "confirmed", "reason": "بررسی پشتیبانی"}
    request(resolve, ruling, token=outsider, expected=403, **once)
    request(resolve, {**ruling, "reason": ""}, token=support, expected=400, **once)
    responses = race(lambda i: request(resolve, ruling, token=support if i else root,
                                      HTTP_IDEMPOTENCY_KEY=str(uuid4()), expected=None)[0])
    require(sorted(responses) == [200, 409, 409], "Multiple decisions for one case")
    event = StaffAudit.objects.get(action="report.resolve")
    key = str(event.idempotency_key)
    receipt = request(resolve, ruling, token=support if event.actor.role == "support" else root,
                      HTTP_IDEMPOTENCY_KEY=key)[1]
    require(receipt["request_id"] == str(event.request_id), "Decision replay lost receipt")
    item = request(sent, token=other)[1]["items"][0]
    require(item["status"] == "confirmed" and item["name"] is None and not {"reason", "subject", "description"}
            .intersection(item), "Private decision leaked")
    request(ME, token=web)
    print("PASS A17 one report and decision, immediate privacy opt-out, no automatic sanctions")

    freeze = {"status": "suspended", "reason": "تعلیق آزمایشی", "revision": 1}
    request(change, freeze, token=support, expected=403, **once)
    request(change, {**freeze, "status": "closed"}, token=root, expected=400, **once)
    with patch("accounts.staff.record", side_effect=RuntimeError("test rollback")):
        try:
            request(change, freeze, token=root, HTTP_IDEMPOTENCY_KEY=str(uuid4()))
        except RuntimeError as err:
            require(str(err) == "test rollback", "Unexpected failure")
        else:
            raise AssertionError("Audit failure was ignored")
    request(ME, token=mobile)
    attempts = race(lambda _: request(change, freeze, token=root, HTTP_IDEMPOTENCY_KEY=str(uuid4()), expected=None)[0])
    require(sorted(attempts) == [200, 409, 409], "Stale account update committed")
    event = StaffAudit.objects.get(action="account.status")
    key = {"HTTP_IDEMPOTENCY_KEY": str(event.idempotency_key)}
    require(request(change, freeze, token=root, **key)[1]["request_id"] == str(event.request_id), "Lost status receipt")
    request(change, {**freeze, "reason": "متفاوت"}, token=root, expected=409, **key)
    for token in (web, mobile):
        request(ME, token=token, expected=401)
        request(settings, token=token, expected=401)
    require(not Session.objects.filter(account_id=target, revoked_at__isnull=True).exists(), "Session not revoked")
    require(request(detail, token=support)[1]["history"][0]["reason"] is None, "Privileged audit leaked")
    require(request(detail, token=root)[1]["history"][0]["reason"] == freeze["reason"], "Missing reason")
    active = {**freeze, "status": "active", "revision": 2, "reason": "رفع تعلیق"}
    request(change, active, token=root, HTTP_IDEMPOTENCY_KEY=str(uuid4()))
    request(VERIFY, pending, peer=peer, expected=400)
    request(ME, token=web, expected=401)
    with patch("accounts.service.RESEND_AFTER", timedelta(0)):
        resumed = login(phone, "login")
    require(request(settings, token=resumed)[1]["revision"] == 3, "Settings lost on reactivation")
    require(StaffAudit.objects.filter(action="account.status").count() == 2, "Wrong audit count")
    print("PASS A17 rollback, race, suspension across clients, pending code denied, fresh login after reactivation")
