"""Request correlation and an allowlist for application and Django logs."""

from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
import json
import logging
from uuid import UUID, uuid4

_current = ContextVar("request_id", default=None)
_events = frozenset({
    "http.response", "http.failure", "write.committed", "write.replayed", "write.conflict",
    "write.failed", "outbox.delivered", "outbox.failed", "worker.completed", "worker.failed",
    "media.unavailable", "media.purge_pending",
    "database.unavailable", "redis.unavailable", "redis.recovered", "redis.notify_failed",
})


def parse_id(raw):
    if not isinstance(raw, str) or len(raw) != 36:
        raise ValueError("Invalid UUID.")
    value = UUID(raw)
    if str(value) != raw:
        raise ValueError("Invalid UUID.")
    return value


@contextmanager
def trace(request_id, *, failure=None):
    token = _current.set(request_id)
    try:
        yield
    except Exception:
        if failure is not None:
            log_event(failure, level=logging.ERROR)
        raise
    finally:
        _current.reset(token)


def log_event(event, *, level=logging.INFO, request_id=None, status=None):
    logging.getLogger("rokan").log(
        level, event, extra={"trace_id": request_id, "status_code": status}
    )


class SafeFormatter(logging.Formatter):
    def format(self, record):
        # Never render % arguments, request objects, SQL, exception strings or traceback text.
        request_id = (
            getattr(record, "trace_id", None)
            or getattr(getattr(record, "request", None), "request_id", None)
            or _current.get()
        )
        code = record.msg if isinstance(record.msg, str) and record.msg in _events else "framework"
        fields = {
            "time": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": logging.getLevelName(record.levelno),
            "event": code,
            "request_id": str(request_id if isinstance(request_id, UUID) else uuid4()),
        }
        status = getattr(record, "status_code", None)
        if type(status) is int and 100 <= status <= 599:
            fields["status"] = status
        return json.dumps(fields, separators=(",", ":"))


class RequestTraceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        raw = request.headers.get("X-Request-ID")
        request.invalid_request_id = False
        try:
            request.request_id = parse_id(raw) if raw is not None else uuid4()
        except ValueError:
            request.request_id = uuid4()
            request.invalid_request_id = True
        with trace(request.request_id):
            response = self.get_response(request)
            response["X-Request-ID"] = str(request.request_id)
            status = response.status_code
            level = logging.ERROR if status >= 500 else logging.WARNING if status >= 400 else logging.INFO
            log_event("http.failure" if status >= 400 else "http.response", level=level, status=status)
            return response
