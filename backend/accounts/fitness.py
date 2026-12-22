"""Fitness profile inputs. Bit positions for multi-selects are stable across releases."""

import base64
from decimal import Decimal
import re
from struct import pack
import zlib

GOALS = ("fitness", "strength", "lose", "gain", "maintain")
LEVELS = ("beginner", "intermediate", "advanced")
LOCATIONS = ("home", "gym", "outside", "mixed")
DAYS = ("sat", "sun", "mon", "tue", "wed", "thu", "fri")
EQUIPMENT = ("dumbbell", "barbell", "machine", "band", "pull_up", "bag", "gloves")
SIDE = 160
PHOTO_BYTES = SIDE * SIDE * 4
FIELDS = {"age", "height_cm", "weight_kg", "goal", "level", "experience_months", "days", "location", "equipment"}


def _integer(value, low, high):
    return type(value) is int and low <= value <= high


def _mask(values, choices):
    if (not isinstance(values, list) or len(values) > len(choices)
            or any(value not in choices for value in values) or len(set(values)) != len(values)):
        return None
    return sum(1 << choices.index(value) for value in values)


def unpack(mask, choices):
    return [value for i, value in enumerate(choices) if mask & (1 << i)]


def validated(fields, photo):
    """Return canonical data or a field-to-message map. Never trust a client-supplied image container."""
    if not isinstance(fields, dict) or set(fields) != FIELDS:
        return None, {"profile": "همهٔ فیلدهای فرم را بررسی کن."}
    data = fields.copy()
    errors = {}
    if not _integer(data["age"], 1, 120):
        errors["age"] = "سن باید بین ۱ تا ۱۲۰ سال باشد."
    if not _integer(data["height_cm"], 50, 250):
        errors["height_cm"] = "قد باید بین ۵۰ تا ۲۵۰ سانتی‌متر باشد."
    if not _integer(data["experience_months"], 0, 1440) or (
        "age" not in errors and data["experience_months"] > data["age"] * 12
    ):
        errors["experience_months"] = "سابقه را به ماه و متناسب با سن وارد کن."
    weight = data["weight_kg"]
    if (not isinstance(weight, str) or not re.fullmatch(r"[0-9]{1,3}(?:\.[0-9])?", weight)
            or not 10 <= Decimal(weight) <= 400):
        errors["weight_kg"] = "وزن باید بین ۱۰ تا ۴۰۰ کیلوگرم و حداکثر با یک رقم اعشار باشد."
    else:
        data["weight_kg"] = Decimal(weight).quantize(Decimal("0.1"))
    for name, choices in (("goal", GOALS), ("level", LEVELS), ("location", LOCATIONS)):
        if data[name] not in choices:
            errors[name] = "یکی از گزینه‌های مجاز را انتخاب کن."
    data["days"] = _mask(data["days"], DAYS)
    data["equipment"] = _mask(data["equipment"], EQUIPMENT)
    if not data["days"]:
        errors["days"] = "حداقل یک روز تمرین انتخاب کن."
    if data["equipment"] is None:
        errors["equipment"] = "فهرست تجهیزات معتبر نیست."
    if photo is None:
        data["photo"] = None
    elif photo != "keep":
        try:
            if not isinstance(photo, str) or len(photo) != 4 * ((PHOTO_BYTES + 2) // 3):
                raise ValueError
            pixels = base64.b64decode(photo, validate=True)
            if len(pixels) != PHOTO_BYTES:
                raise ValueError
            data["photo"] = pixels
        except ValueError:
            errors["photo"] = "عکس معتبر نیست. تصویر دیگری انتخاب کن."
    return (None, errors) if errors else (data, {})


def photo_png(pixels):
    """Encode fixed-size RGBA into a metadata-free PNG without decoding uploaded files."""
    if pixels is None:
        return None

    def chunk(tag, data):
        return pack(">I", len(data)) + tag + data + pack(">I", zlib.crc32(tag + data))

    header = pack(">IIBBBBB", SIDE, SIDE, 8, 6, 0, 0, 0)
    width = SIDE * 4
    rows = b"".join(b"\0" + bytes(pixels[i:i + width]) for i in range(0, PHOTO_BYTES, width))
    image = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
             + chunk(b"IDAT", zlib.compress(rows, 1)) + chunk(b"IEND", b""))
    return base64.b64encode(image).decode("ascii")
