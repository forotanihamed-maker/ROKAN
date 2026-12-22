"""HTTP v1 metadata and replay handling for pre-authorized write handlers."""

from datetime import datetime, timezone

from django.http import JsonResponse
from django.utils.cache import add_never_cache_headers

from jobs.operations import IdempotencyConflict
from rokan.tracing import parse_id


def reply(request, status, **body):
    now = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    response = JsonResponse(
        {"api_version": 1, "request_id": str(request.request_id), "server_time": now, **body},
        status=status,
        json_dumps_params={"ensure_ascii": False},
    )
    add_never_cache_headers(response)
    return response


def error(request, code, message, status=400):
    return reply(request, status, error={"code": code, "message": message})


def write_response(request, submit):
    """Call only after authentication, resource authorization and payload validation."""
    if request.invalid_request_id:
        return error(request, "invalid_request_id", "شناسهٔ درخواست معتبر نیست.")
    try:
        key = parse_id(request.headers.get("Idempotency-Key"))
    except ValueError:
        return error(request, "invalid_idempotency_key", "کلید ثبت درخواست معتبر نیست.")
    try:
        result = submit(key=key, request_id=request.request_id)
    except IdempotencyConflict:
        return error(request, "idempotency_conflict", "این کلید برای محتوای دیگری استفاده شده است.", 409)
    return reply(request, result.status, data=result.data)
