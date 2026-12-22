"""Transient worker state and a bounded wake-up queue. PostgreSQL owns all jobs."""

import logging
import time
from functools import lru_cache

from django.conf import settings
from redis import Redis
from redis.backoff import NoBackoff
from redis.exceptions import RedisError
from redis.retry import Retry

log = logging.getLogger(__name__)
WAKE = f"{settings.QUEUE_PREFIX}:probe:wake"
HEARTBEAT = f"{settings.QUEUE_PREFIX}:probe:alive"


@lru_cache(maxsize=1)
def client():
    return Redis(**settings.REDIS_OPTIONS, retry=Retry(NoBackoff(), 0))


def notify(request_id=None):
    try:
        with client().pipeline() as pipe:
            pipe.rpush(WAKE, "1").ltrim(WAKE, -64, -1).expire(WAKE, 60).execute()
    except RedisError:
        log.warning("redis.notify_failed", extra={"trace_id": request_id})


def heartbeat():
    try:
        client().set(HEARTBEAT, "1", ex=10)
        return True
    except RedisError:
        return False


def wait_for_work():
    try:
        client().blpop(WAKE, timeout=1)
    except RedisError:
        time.sleep(1)
