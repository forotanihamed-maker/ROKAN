from django.db.models import Count, Q
from django.utils import timezone

from contracts.http import error, reply
from rokan.tracing import parse_id

from . import members, privacy, staff
from .member_policy import DECISIONS, PREFERENCES, STATUSES, clean_text
from .models import Account, PrivacyDecision, Session, StaffAudit, ViolationReport
from .policy import mobile_number
from .staff_policy import permits
from .staff_views import _denied, _invalid, _paginate
from .views import endpoint


def _snapshot(owner):
    return {"revision": owner.settings_revision, "display_name": owner.display_name, "public_code": owner.public_code,
            "options": {name: getattr(owner, name) for name in PREFERENCES}}


def _expired(request):
    return error(request, "invalid_session", "نشست معتبر نیست. دوباره وارد شوید.", 401)


@endpoint("GET")
def settings(request, current):
    return reply(request, 200, data=_snapshot(current.account))


@endpoint("POST", "revision", "display_name", "options", limit=2048)
def save_settings(request, current, **fields):
    try:
        owner = members.update_preferences(current, **fields)
    except PermissionError:
        return _expired(request)
    except ValueError:
        return _invalid(request)
    except staff.Conflict:
        return error(request, "settings_conflict", "تنظیمات در دستگاه دیگری تغییر کرده است.", 409)
    return reply(request, 200, data=_snapshot(owner))


def _receipt(row):
    return {"id": row.pk, "status": row.status, "created_at": row.created_at, "category": row.category}


@endpoint("GET")
def my_reports(request, current):
    # No public account lookup. Recompute the public label on every read so opt-out is immediate.
    rows = ViolationReport.objects.filter(reporter_id=current.account_id).select_related("subject")[:20]
    return reply(request, 200, data={"items": [
        {**_receipt(row), "name": row.subject.display_name if row.subject.show_name
         and row.subject.status == "active" else None} for row in rows
    ]})


@endpoint("POST", "public_code", "category", "description", limit=4096)
def file_report(request, current, public_code, category, description):
    try:
        report = members.submit(current, parse_id(public_code), parse_id(request.headers.get("Idempotency-Key")),
                                category, description)
    except PermissionError:
        return _expired(request)
    except ValueError:
        return error(request, "invalid_report", "شناسهٔ ورزشکار دیگری و شرح معتبر را وارد کن.")
    except staff.Conflict:
        return error(request, "report_conflict", "این درخواست یا یک گزارش باز برای این حساب قبلاً ثبت شده است.", 409)
    return reply(request, 200, data={"id": report.pk})


def _allowed(current, permission):
    return permits(current.member.role, current.member.scope, permission)


def _identity(owner):
    return {"id": owner.pk, "public_code": owner.public_code, "display_name": owner.display_name,
            "phone_suffix": owner.phone[-4:] if owner.phone and owner.status != "closed" else None, "status": owner.status, "revision": owner.status_revision,
            "created_at": owner.created_at}


def _search(query):
    term = clean_text(query, 0, 80)
    if not term:
        return Q()
    try:
        code = parse_id(term.lower())
        return Q(pk=code) | Q(public_code=code) | Q(pk__in=PrivacyDecision.objects.filter(
            pk=code, closed=True).values("account_id"))
    except ValueError:
        pass
    try:
        return Q(phone=mobile_number(term))
    except ValueError:
        return Q(display_name__icontains=term)


@endpoint("POST", "page", "query", "status", authenticate=staff.authenticated)
def directory(request, current, page, query, status):
    if not _allowed(current, "user.read"):
        return _denied(request)
    if status not in ("all", *STATUSES):
        return _invalid(request)
    try:
        rows = Account.objects.filter(_search(query))
    except ValueError:
        return _invalid(request)
    if status != "all":
        rows = rows.filter(status=status)
    return _paginate(request, rows.order_by("-created_at", "-pk"), page, _identity)


@endpoint("GET", authenticate=staff.authenticated)
def detail(request, current, account_id):
    if not _allowed(current, "user.read"):
        return _denied(request)
    owner = Account.objects.filter(pk=account_id).first()
    if not owner:
        return error(request, "account_missing", "حساب پیدا نشد.", 404)
    closed = PrivacyDecision.objects.filter(account=owner, closed=True).first() if owner.status == "closed" else None
    sessions = Session.objects.filter(account=owner).order_by("-created_at", "-pk")[:10]
    now = timezone.now()
    events = StaffAudit.objects.filter(target_type="account", target_id=owner.pk).order_by("-occurred_at", "-pk")[:10]
    reports = owner.received_reports.aggregate(total=Count("pk"), pending=Count("pk", filter=Q(status="open")))
    return reply(request, 200, data={
        **_identity(owner), "reports": reports, "deletion": privacy.receipt(closed) if closed else None,
        "sessions": [{"client": s.client, "created_at": s.created_at,
                      "active": owner.status == "active" and not s.revoked_at and s.expires_at > now}
                     for s in sessions],
        "history": [{"at": e.occurred_at, "status": e.after["status"], "request_id": e.request_id,
                     "reason": e.reason if _allowed(current, "audit.read") else None} for e in events],
    })


@endpoint("POST", "page", "query", "status", authenticate=staff.authenticated)
def queue(request, current, page, query, status):
    if not _allowed(current, "report.resolve"):
        return _denied(request)
    if status not in ("all", "open", *DECISIONS):
        return _invalid(request)
    try:
        subjects = Account.objects.filter(_search(query))
    except ValueError:
        return _invalid(request)
    rows = ViolationReport.objects.select_related("subject")
    if query.strip():
        condition = Q(subject__in=subjects)
        try:
            condition |= Q(pk=parse_id(query.strip().lower()))
        except ValueError:
            pass
        rows = rows.filter(condition)
    if status != "all":
        rows = rows.filter(status=status)
    return _paginate(request, rows, page, lambda row: {
        **_receipt(row), "description": row.description, "subject": _identity(row.subject),
        "resolved_at": row.resolved_at, "reason": row.reason,
    })


def _write(request, current, operation, target, fields):
    try:
        key = parse_id(request.headers.get("Idempotency-Key"))
        event = operation(current, target, request.request_id, key, **fields)
    except ValueError:
        return _invalid(request)
    except PermissionError:
        return _denied(request)
    except (Account.DoesNotExist, ViolationReport.DoesNotExist):
        return error(request, "resource_missing", "پرونده پیدا نشد.", 404)
    except staff.Conflict:
        return error(request, "moderation_conflict", "پرونده تغییر کرده است. وضعیت تازه را دریافت کنید.", 409)
    return reply(request, 200, data={"request_id": event.request_id, "status": event.after["status"]})


@endpoint("POST", "status", "reason", "revision", limit=2048, authenticate=staff.authenticated)
def change_status(request, current, account_id, **fields):
    if not _allowed(current, "user.suspend"):
        return _denied(request)
    return _write(request, current, members.set_status, account_id, fields)


@endpoint("POST", "status", "reason", limit=2048, authenticate=staff.authenticated)
def resolve(request, current, report_id, **fields):
    if not _allowed(current, "report.resolve"):
        return _denied(request)
    return _write(request, current, members.resolve, report_id, fields)
