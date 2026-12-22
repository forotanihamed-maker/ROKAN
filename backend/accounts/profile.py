from django.db import transaction
from django.utils import timezone

from contracts.http import error, reply

from .fitness import DAYS, EQUIPMENT, FIELDS, photo_png, unpack, validated
from .models import Account, FitnessProfile, Session
from .views import endpoint


def _snapshot(request, row):
    data = {"revision": 0, "profile": None, "photo_png": None}
    if row:
        fields = {name: getattr(row, name) for name in FIELDS}
        fields["days"] = unpack(row.days, DAYS)
        fields["equipment"] = unpack(row.equipment, EQUIPMENT)
        fields["weight_kg"] = str(row.weight_kg)
        data = {"revision": row.revision, "profile": fields, "photo_png": photo_png(row.photo)}
    return reply(request, 200, data=data)


@endpoint("GET")
def read_profile(request, current):
    return _snapshot(request, FitnessProfile.objects.filter(pk=current.account_id).first())


@endpoint("POST", "revision", "profile", "photo", limit=144 * 1024)
def save_profile(request, current, revision, profile, photo):
    if type(revision) is not int or not 0 <= revision < 2_147_483_647:
        return error(request, "invalid_revision", "نسخهٔ پروفایل معتبر نیست.")
    data, errors = validated(profile, photo)
    if errors:
        return reply(request, 400, error={
            "code": "invalid_profile", "message": "موارد مشخص‌شده را اصلاح کن.", "fields": errors,
        })

    # Lock the account even for the first save, then recheck the session after any concurrent recovery.
    with transaction.atomic():
        owner = Account.objects.select_for_update().get(pk=current.account_id)
        if owner.status != "active" or not Session.objects.select_for_update().filter(
            pk=current.pk, account=owner, revoked_at__isnull=True, expires_at__gt=timezone.now(),
        ).exists():
            return error(request, "invalid_session", "نشست معتبر نیست. دوباره وارد شوید.", 401)
        row = FitnessProfile.objects.filter(pk=owner.pk).first()
        version = row.revision if row else 0
        if version != revision:
            # Lost response: repeating precisely the accepted change is safe.
            if version != revision + 1 or any(getattr(row, k) != v for k, v in data.items()):
                return error(request, "profile_conflict", "پروفایل در دستگاه دیگری تغییر کرده است.", 409)
        else:
            if row is None:
                row = FitnessProfile(account=owner)
            for name, value in data.items():
                setattr(row, name, value)
            row.revision = version + 1
            row.save(force_insert=version == 0, force_update=version > 0)
    return _snapshot(request, row)
