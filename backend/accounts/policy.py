"""Input and lifetime rules shared by the authentication endpoints and simulator."""

from datetime import timedelta
from ipaddress import ip_address
import re

CODE_LIFETIME = timedelta(minutes=2)
RESEND_AFTER = timedelta(seconds=60)
ATTEMPTS = 5
SESSION_LIFETIME = timedelta(days=7)
SESSION_LIMIT = 10
PURPOSES = ("register", "login", "recovery")
CLIENTS = ("android", "web")

_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def mobile_number(value):
    if not isinstance(value, str) or len(value) > 24:
        raise ValueError
    phone = value.strip().translate(_DIGITS)
    if phone.startswith("+98"):
        phone = "0" + phone[3:]
    elif phone.startswith("0098"):
        phone = "0" + phone[4:]
    if not re.fullmatch(r"09[0-9]{9}", phone):
        raise ValueError
    return phone


def verification_code(value):
    if not isinstance(value, str) or len(value) != 6:
        raise ValueError
    code = value.translate(_DIGITS)
    if not re.fullmatch("[0-9]{6}", code):
        raise ValueError
    return code


def peer_address(value):
    # The loopback server has no trusted forwarding proxy.
    if not isinstance(value, str) or "%" in value:
        raise ValueError
    address = ip_address(value)
    return getattr(address, "ipv4_mapped", None) or address
