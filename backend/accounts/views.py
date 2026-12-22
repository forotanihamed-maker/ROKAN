"""Versioned JSON authentication API. No browser cookie is accepted as authority."""

from functools import wraps
import json

from django.conf import settings
from django.core.exceptions import RequestDataTooBig
from django.db import OperationalError
from django.views.decorators.csrf import csrf_exempt

from contracts.http import error, reply
from rokan.tracing import parse_id

from . import delivery, service
from .policy import CLIENTS, PURPOSES, RESEND_AFTER, SESSION_LIMIT, mobile_number, peer_address, verification_code


def _unique(pairs):
    body = dict(pairs)
    if len(body) != len(pairs):
        raise ValueError
    return body


def _body(request, fields, limit):
    if request.content_type != "application/json" or int(request.META.get("CONTENT_LENGTH") or 0) > limit:
        raise ValueError
    raw = request.read(limit + 1)
    if len(raw) > limit:
        raise ValueError
    body = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    if not isinstance(body, dict) or set(body) != set(fields):
        raise ValueError
    return body


def _unavailable(request):
    response = error(request, "auth_unavailable", "سرویس ورود موقتاً در دسترس نیست.", 503)
    response["Retry-After"] = str(int(RESEND_AFTER.total_seconds()))
    return response


def endpoint(method, *fields, private=True, limit=1024, authenticate=service.authenticated):
    def decorate(view):
        # JSON only; there are no ambient credentials. Private requests require Authorization.
        @csrf_exempt
        @wraps(view)
        def handle(request, **kwargs):
            if request.method != method:
                response = error(request, "method_not_allowed", "روش درخواست مجاز نیست.", 405)
                response["Allow"] = method
                return response
            if request.invalid_request_id:
                return error(request, "invalid_request_id", "شناسهٔ درخواست معتبر نیست.")
            try:
                peer = peer_address(request.META.get("REMOTE_ADDR"))
                local = settings.OTP_CHANNEL == "local" and peer.is_loopback
                if not request.is_secure() and not local:
                    return error(request, "secure_transport_required", "اتصال امن لازم است.", 403)
                if settings.OTP_CHANNEL == "local" and not local:
                    return error(request, "local_only", "دسترسی مجاز نیست.", 403)
                if request.GET:
                    raise ValueError
                data = _body(request, fields, limit) if method == "POST" else {}
                if "phone" in fields:
                    data["phone"] = mobile_number(data["phone"])
                    data["peer"] = peer
                if "purpose" in fields and data["purpose"] not in PURPOSES:
                    raise ValueError
                if "code" in fields:
                    data["code"] = verification_code(data["code"])
                    data["challenge_id"] = parse_id(data["challenge_id"])
                    if "client" in fields and data["client"] not in CLIENTS:
                        raise ValueError
            except (ValueError, RecursionError, RequestDataTooBig):
                return error(request, "invalid_input", "اطلاعات درخواست معتبر نیست.")
            if settings.OTP_CHANNEL != "local" or not settings.DATABASES["default"].get("NAME"):
                return _unavailable(request)
            try:
                if private:
                    current = authenticate(request)
                    if current is None:
                        response = error(request, "invalid_session", "نشست معتبر نیست. دوباره وارد شوید.", 401)
                        response["WWW-Authenticate"] = "Bearer"
                        return response
                    data["current"] = current
                return view(request, **data, **kwargs)
            except service.Limited as exc:
                if isinstance(exc, service.Exhausted):
                    response = error(request, "code_exhausted", "تعداد تلاش‌ها به پایان رسید. کد تازه بگیرید.", 429)
                else:
                    response = error(request, "rate_limited", "کمی صبر کنید و دوباره تلاش کنید.", 429)
                response["Retry-After"] = str(exc.seconds)
                return response
            except (delivery.Unavailable, OperationalError):
                return _unavailable(request)

        return handle
    return decorate


def account_data(account):
    return {"id": account.pk, "display_name": account.display_name, "status": account.status}


def session_data(session, current):
    return {
        "id": session.pk, "client": session.client, "current": session.pk == current.pk,
        "created_at": session.created_at, "expires_at": session.expires_at,
    }


@endpoint("POST", "phone", "purpose", private=False)
def challenge(request, phone, purpose, peer):
    item = service.issue(phone, purpose, peer)
    return reply(request, 202, data={
        "challenge_id": item.challenge_id, "expires_at": item.expires_at,
        "resend_after": int(RESEND_AFTER.total_seconds()),
    })


@endpoint("POST", "phone", "challenge_id", "code", "client", private=False)
def verify(request, phone, challenge_id, code, client, peer):
    result = service.verify(phone, challenge_id, code, client, peer)
    if result is service.SUSPENDED:
        return error(request, "account_suspended", "حساب تعلیق شده است. برای پیگیری با پشتیبانی تماس بگیرید.")
    if result is None:
        return error(request, "invalid_code", "کد یا درخواست معتبر نیست. در صورت نیاز کد تازه بگیرید.")
    current, token = result
    return reply(request, 200, data={
        "access_token": token, "token_type": "Bearer", "account": account_data(current.account),
        "session": session_data(current, current),
    })


@endpoint("GET")
def me(request, current):
    return reply(request, 200, data=account_data(current.account))


@endpoint("GET")
def sessions(request, current):
    return reply(request, 200, data=[session_data(s, current) for s in service.sessions_for(current)],
                 page={"limit": SESSION_LIMIT, "next_cursor": None})


@endpoint("POST")
def revoke(request, current, session_id):
    if not service.revoke(current, session_id):
        return error(request, "session_not_found", "نشست پیدا نشد.", 404)
    return reply(request, 200, data={"revoked": True})


@endpoint("POST")
def logout(request, current):
    service.revoke(current, current.pk)
    return reply(request, 200, data={"revoked": True})
