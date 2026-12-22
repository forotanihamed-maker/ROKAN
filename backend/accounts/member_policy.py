"""Athlete preference and moderation rules shared by HTTP and domain tests."""

from .staff_policy import valid_reason

PREFERENCES = ("show_name", "allow_invites", "motivation", "training", "challenges", "results")
CATEGORIES = ("abuse", "cheating", "spam", "other")
DECISIONS = ("confirmed", "dismissed")
STATUSES = ("active", "suspended", "closed")


def clean_text(value, minimum, maximum):
    if (not isinstance(value, str) or not minimum <= len(value.strip()) <= maximum
            or not all(c.isprintable() or c == "\u200c" for c in value)):
        raise ValueError
    return value.strip()


def valid_revision(value):
    return type(value) is int and 0 <= value < 2147483647


def preferences(revision, display_name, options):
    if (not valid_revision(revision) or not isinstance(options, dict) or set(options) != set(PREFERENCES)
            or not all(type(v) is bool for v in options.values())):
        raise ValueError
    return {"display_name": clean_text(display_name, 2, 60), **options}


def transition_allowed(previous, requested):
    return (previous, requested) in (("active", "suspended"), ("suspended", "active"))


def decision(value, reason, *, account=False):
    if value not in (("active", "suspended") if account else DECISIONS) or not valid_reason(reason):
        raise ValueError
    return reason.strip()
