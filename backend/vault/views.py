"""A signed URL is only useful to the current authorized owner over TLS."""

from pathlib import Path
from uuid import UUID

from django.conf import settings
from django.core import signing
from django.http import FileResponse
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from accounts import privacy
from accounts.service import authenticated
from contracts.http import error, reply

from .models import PrivateFile
from .retention import LIFETIME

SALT = "rokan.private-file.v1"


def _authorized(request, file_id):
    if not request.is_secure() or not settings.PRIVATE_FILE_ROOT:
        return None
    # Only the loopback staging adapter sets the synthetic WSGI identity.
    actor = request.META.get("rokan.actor")
    if not isinstance(actor, UUID):
        current = authenticated(request)
        if current is None:
            return None
        actor = current.account_id
        row = privacy.latest(actor)
        if not privacy.permits(privacy.options(row), "upload"):
            return None
        return PrivateFile.objects.filter(
            pk=file_id, owner_id=actor, revoked_at__isnull=True, purged_at__isnull=True,
            created_at__gt=timezone.now() - LIFETIME,
        ).first()
    return PrivateFile.objects.filter(pk=file_id, owner_id=actor, revoked_at__isnull=True).first()


def _unavailable(request):
    return error(request, "file_unavailable", "فایل در دسترس نیست.", 404)


def _signer(item):
    # Bind the link without exposing the owner or the content digest in its URL.
    return signing.TimestampSigner(salt=f"{SALT}:{item.owner_id}:{item.sha256}")


@never_cache
@require_safe
def issue_link(request, file_id):
    item = _authorized(request, file_id)
    if item is None:
        return _unavailable(request)
    token = _signer(item).sign(item.pk.hex)
    path = reverse("private-content", args=[item.pk])
    return reply(request, 200, data={
        "url": f"{path}?token={token}",
        "expires_in": settings.PRIVATE_LINK_SECONDS,
    })


@never_cache
@require_safe
def download(request, file_id):
    item = _authorized(request, file_id)
    if item is None:
        return _unavailable(request)
    tokens = request.GET.getlist("token")
    if len(tokens) != 1 or len(tokens[0]) > 512:
        return _unavailable(request)
    try:
        identity = _signer(item).unsign(tokens[0], max_age=settings.PRIVATE_LINK_SECONDS)
    except signing.BadSignature:
        return _unavailable(request)
    if identity != item.pk.hex:
        return _unavailable(request)

    root = Path(settings.PRIVATE_FILE_ROOT).resolve()
    path = root / item.pk.hex
    try:
        if path.resolve().parent != root or path.is_symlink() or not path.is_file():
            return _unavailable(request)
        source = path.open("rb")
    except OSError:
        return _unavailable(request)
    response = FileResponse(source, content_type="application/octet-stream", as_attachment=True,
                            filename="rokan-file.bin")
    response["Referrer-Policy"] = "no-referrer"
    return response
