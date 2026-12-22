from django.db.models import Exists, OuterRef, Q

from contracts.http import error, reply
from contracts.samples import LESSONS
from rokan.tracing import parse_id

from . import staff
from .models import StaffAudit, StaffMember
from .policy import RESEND_AFTER
from .staff_policy import PERMISSIONS, can_change, permits
from .views import endpoint

PAGE_SIZE = 15


def _denied(request):
    return error(request, "staff_denied", "به این بخش دسترسی ندارید.", 403)


def _invalid(request):
    return error(request, "invalid_input", "اطلاعات درخواست معتبر نیست.")


def _info(member):
    return {"id": member.pk, "display_name": member.display_name, **staff.grant(member)}


def _identity(current):
    return {"member": _info(current.member), "permissions": PERMISSIONS[current.member.role],
            "expires_at": current.expires_at}


@endpoint("POST", "phone", "password", private=False, limit=2048)
def challenge(request, phone, password, peer):
    if not isinstance(password, str) or not 1 <= len(password) <= 128:
        return _invalid(request)
    item = staff.issue(phone, password, peer)
    if not item:
        return error(request, "invalid_credentials", "اطلاعات ورود مدیر معتبر نیست.")
    return reply(request, 202, data={"challenge_id": item.challenge_id, "expires_at": item.expires_at,
                                    "resend_after": int(RESEND_AFTER.total_seconds())})


@endpoint("POST", "phone", "challenge_id", "code", private=False)
def verify(request, phone, challenge_id, code, peer):
    result = staff.verify(phone, challenge_id, code, peer, request.request_id)
    if not result:
        return error(request, "invalid_code", "کد معتبر نیست یا اعتبار آن تمام شده است.")
    current, token = result
    return reply(request, 200, data={"access_token": token, **_identity(current)})


@endpoint("GET", authenticate=staff.authenticated)
def me(request, current):
    return reply(request, 200, data=_identity(current))


@endpoint("POST", authenticate=staff.authenticated)
def logout(request, current):
    staff.logout(current, request.request_id)
    return reply(request, 200, data={"revoked": True})


def _paginate(request, rows, page, render):
    if type(page) is not int or not 1 <= page <= 10000:
        return _invalid(request)
    start = (page - 1) * PAGE_SIZE
    chunk = list(rows[start:start + PAGE_SIZE + 1])
    return reply(request, 200, data={"items": [render(row) for row in chunk[:PAGE_SIZE]],
                                     "page": page, "has_more": len(chunk) > PAGE_SIZE})


@endpoint("POST", "page", "query", authenticate=staff.authenticated)
def directory(request, current, page, query):
    actor = current.member
    if not permits(actor.role, actor.scope, "staff.manage"):
        return _denied(request)
    if not isinstance(query, str) or len(query) > 80:
        return _invalid(request)
    rows = StaffMember.objects.filter(display_name__icontains=query.strip()).annotate(
        online=Exists(staff.active().filter(member_id=OuterRef("pk"))),
    ).order_by("display_name", "pk")
    return _paginate(request, rows, page, lambda row: {
        **_info(row), "has_session": row.online, "editable": can_change(actor, row),
    })


@endpoint("POST", "action", "revision", "role", "scope", "reason",
          limit=4096, authenticate=staff.authenticated)
def change(request, current, member_id, **fields):
    if not permits(current.member.role, current.member.scope, "staff.manage"):
        return _denied(request)
    try:
        key = parse_id(request.headers.get("Idempotency-Key"))
        event = staff.change(current, member_id, request.request_id, key, **fields)
    except PermissionError:
        return _denied(request)
    except ValueError:
        return _invalid(request)
    except staff.Conflict:
        return error(request, "staff_conflict", "اطلاعات تغییر کرده است. فهرست را دوباره دریافت کنید.", 409)
    return reply(request, 200, data={"event_id": event.pk, "request_id": event.request_id,
                                     "target_id": event.target_id, "grant": event.after})


@endpoint("POST", "page", "query", authenticate=staff.authenticated)
def audit(request, current, page, query):
    if not permits(current.member.role, current.member.scope, "audit.read"):
        return _denied(request)
    if not isinstance(query, str) or len(query) > 80:
        return _invalid(request)
    rows = StaffAudit.objects.select_related("actor").order_by("-occurred_at", "-pk")
    if query.strip():
        term = query.strip()
        rows = rows.filter(Q(actor__display_name__icontains=term) | Q(request_id__icontains=term)
                           | Q(target_id__icontains=term) | Q(reason__icontains=term))
    return _paginate(request, rows, page, lambda row: {
        "id": row.pk, "actor_id": row.actor_id, "actor_name": row.actor.display_name if row.actor else None,
        "occurred_at": row.occurred_at, "action": row.action, "target_type": row.target_type,
        "target_id": row.target_id, "request_id": row.request_id, "reason": row.reason,
        "before": row.before, "after": row.after,
    })


def _lessons(member):
    return [lesson for lesson in LESSONS if permits(
        member.role, member.scope, "lesson.read", sport=lesson["sport"],
    )]


@endpoint("GET", authenticate=staff.authenticated)
def lessons(request, current):
    if "lesson.read" not in PERMISSIONS[current.member.role]:
        return _denied(request)
    return reply(request, 200, data=_lessons(current.member))


@endpoint("GET", authenticate=staff.authenticated)
def lesson(request, current, lesson_id):
    row = next((item for item in _lessons(current.member) if item["id"] == str(lesson_id)), None)
    if not row:
        return error(request, "lesson_unavailable", "درس در دسترس نیست.", 404)
    return reply(request, 200, data=row)
