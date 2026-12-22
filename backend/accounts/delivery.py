"""Fake SMS inbox for the isolated loopback environment. Never returned by HTTP."""

import re
from uuid import UUID

from django.conf import settings
from redis import Redis
from redis.backoff import NoBackoff
from redis.exceptions import RedisError
from redis.retry import Retry

from .policy import CODE_LIFETIME


class Unavailable(Exception):
    pass


def enabled():
    return (settings.OTP_CHANNEL == "local"
            and settings.REDIS_OPTIONS["host"] in {"127.0.0.1", "::1"}
            and bool(settings.REDIS_OPTIONS["password"]))


def allowed(phone):
    return enabled() and bool(re.fullmatch("090000000[0-9]{2}", phone))


def _mailbox(challenge_id: UUID):
    if not enabled():
        raise Unavailable
    return f"{settings.QUEUE_PREFIX}:otp:{challenge_id.hex}"


def deliver(phone, challenge_id, code):
    if not allowed(phone):
        raise Unavailable
    try:
        with Redis(**settings.REDIS_OPTIONS, retry=Retry(NoBackoff(), 0)) as redis:
            if not redis.set(_mailbox(challenge_id), code, ex=int(CODE_LIFETIME.total_seconds()), nx=True):
                raise Unavailable
    except RedisError:
        raise Unavailable from None


def take_local_code(challenge_id):
    """Only for the operator's terminal and integration tests. One read per delivery."""
    key = _mailbox(challenge_id)
    try:
        with Redis(**settings.REDIS_OPTIONS, retry=Retry(NoBackoff(), 0)) as redis:
            with redis.pipeline(transaction=True) as pipe:
                value, _ = pipe.get(key).delete(key).execute()
        return value.decode("ascii") if value else None
    except RedisError:
        raise Unavailable from None
