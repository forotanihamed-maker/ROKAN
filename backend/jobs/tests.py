from unittest.mock import patch

from django.test import SimpleTestCase
from redis.exceptions import ConnectionError

from . import signals
from .domain import square


class ProbeTests(SimpleTestCase):
    def test_valid_inputs(self):
        self.assertEqual(square(1), 1)
        self.assertEqual(square(1_000_000), 1_000_000_000_000)

    def test_invalid_inputs(self):
        for value in (0, -1, 1_000_001, True, 2.5, "12", None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                square(value)

    @patch("jobs.signals.client", side_effect=ConnectionError("offline"))
    def test_redis_failure_is_not_a_job_failure(self, _client):
        with self.assertLogs("jobs.signals", level="WARNING"):
            signals.notify()
        self.assertFalse(signals.heartbeat())
