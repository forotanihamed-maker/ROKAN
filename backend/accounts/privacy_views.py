from django.db import DatabaseError

from contracts.http import error, reply
from vault import retention
from . import privacy, service, staff
from .member_views import _expired
from .policy import RESEND_AFTER
from .views import endpoint


def _snapshot(row):
    return {"revision": row.revision if row else 0, "policy": privacy.POLICY,
            "choices": privacy.options(row), "recorded_at": row.recorded_at if row else None,
            "retention_hours": int(retention.LIFETIME.total_seconds() // 3600)}


def _offline(request):
    return error(request, "privacy_unavailable", "ثبت تغییر ممکن نشد. دوباره تلاش کنید.", 503)


@endpoint("GET")
def read(request, current):
    return reply(request, 200, data=_snapshot(privacy.latest(current.account_id)))


@endpoint("POST", "revision", "policy", "choice", "enabled")
def save(request, current, **fields):
    try:
        row = privacy.decide(current, **fields)
    except PermissionError:
        return _expired(request)
    except OSError:
        return _offline(request)
    except ValueError:
        return error(request, "invalid_input", "مجوز یا نسخهٔ سیاست معتبر نیست.")
    except staff.Conflict:
        return error(request, "privacy_conflict", "مجوزها تغییر کرده‌اند. وضعیت را دوباره بخوانید.", 409)
    if not fields["enabled"] and fields["choice"] in ("storage", "upload"):
        retention.purge(current.account_id)
    return reply(request, 200, data=_snapshot(row))


@endpoint("POST")
def challenge(request, current):
    item = service.send_code(current.account.phone, privacy.close_key(current), "recovery")
    return reply(request, 202, data={
        "challenge_id": item.challenge_id, "expires_at": item.expires_at,
        "resend_after": int(RESEND_AFTER.total_seconds()),
    })


@endpoint("POST", "challenge_id", "code", "confirm")
def confirm(request, current, challenge_id, code, confirm):
    if confirm is not True:
        return error(request, "invalid_input", "تأیید نهایی حذف لازم است.")
    try:
        event = privacy.close(current, challenge_id, code)
    except PermissionError:
        return _expired(request)
    except OSError:
        return _offline(request)
    if not event:
        return error(request, "invalid_code", "کد حذف معتبر نیست یا منقضی شده است.")
    # All access is already revoked. A transient storage failure cannot reopen the account.
    try:
        retention.purge(event.account_id)
        data = privacy.receipt(event)
    except DatabaseError:
        data = {"id": event.pk, "closed_at": event.recorded_at, "pending_files": None}
    return reply(request, 200, data=data)
