"""A read-only contract probe. Never read application tables or accept user records."""

import json
from importlib.resources import files

from .http import error, reply

EXAMPLES = json.loads(files("contracts").joinpath("v1/examples.json").read_text(encoding="utf-8"))
LESSONS = EXAMPLES["lessons"]["data"]
# Opaque, stable positions in the fixed sample set. No offsets into private data.
AFTER = {f"v1.{item['id']}": index for index, item in enumerate(LESSONS, 1)}


def sample_lessons(request):
    if request.invalid_request_id:
        return error(request, "invalid_request_id", "شناسهٔ درخواست معتبر نیست.")
    if request.method not in ("GET", "HEAD"):
        response = error(request, "method_not_allowed", "این مسیر فقط خواندنی است.", 405)
        response["Allow"] = "GET, HEAD"
        return response

    query = request.GET
    if any(key not in {"limit", "cursor"} or len(values) != 1 for key, values in query.lists()):
        return error(request, "invalid_query", "پارامتر ناشناخته یا تکراری است.")
    raw = query.get("limit", "20")
    if not (raw.isascii() and raw.isdecimal() and len(raw) <= 2 and 1 <= int(raw) <= 50):
        return error(request, "invalid_limit", "اندازهٔ صفحه باید بین ۱ تا ۵۰ باشد.")
    limit = int(raw)
    cursor = query.get("cursor")
    if cursor is not None and cursor not in AFTER:
        return reply(request, 400, error=EXAMPLES["error"]["error"])
    start = AFTER[cursor] if cursor is not None else 0
    items = LESSONS[start : start + limit]
    next_cursor = f"v1.{items[-1]['id']}" if start + limit < len(LESSONS) else None
    return reply(request, 200, data=items, page={"limit": limit, "next_cursor": next_cursor})
