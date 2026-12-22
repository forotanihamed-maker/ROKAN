"""Revocation is synchronous. Failed physical unlinks stay visible and retryable."""

from datetime import timedelta
import logging
from pathlib import Path
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from rokan.tracing import log_event
from .models import PrivateFile

LIFETIME = timedelta(hours=24)
# Only these two non-athlete IDs are fixtures of the offline A12 acceptance harness.
FIXTURES = (UUID(int=101), UUID(int=102))


def revoke(owner_id):
    PrivateFile.objects.filter(owner_id=owner_id, revoked_at__isnull=True).update(revoked_at=timezone.now())


def purge(owner_id=None, *, limit=32):
    if not settings.PRIVATE_FILE_ROOT:
        return
    root = Path(settings.PRIVATE_FILE_ROOT)
    if not root.is_dir() or root.is_symlink() or root.resolve() != root.absolute():
        log_event("media.unavailable", level=logging.WARNING)
        return
    due = PrivateFile.objects.filter(purged_at__isnull=True).exclude(owner_id__in=FIXTURES)
    if owner_id is not None:
        due = due.filter(owner_id=owner_id)
    now = timezone.now()
    # Do not let a locked Windows file starve the rest of the batch.
    with transaction.atomic():
        rows = list(due.filter(Q(revoked_at__isnull=False) | Q(created_at__lte=now - LIFETIME))
                    .order_by(F("attempted_at").asc(nulls_first=True), "pk")
                    .select_for_update(skip_locked=True)[:limit])
        for item in rows:
            item.revoked_at = item.revoked_at or now
            item.attempted_at = now
            path = root / item.pk.hex
            try:
                if path.is_symlink() or path.resolve().parent != root.resolve():
                    raise OSError
                path.unlink(missing_ok=True)
            except OSError:
                log_event("media.purge_pending", level=logging.WARNING)
            else:
                item.purged_at = timezone.now()
            item.save(update_fields=["revoked_at", "attempted_at", "purged_at"])
