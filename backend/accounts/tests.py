from io import StringIO
from unittest.mock import patch
from uuid import uuid4

from django.core.management import call_command, CommandError
from django.test import SimpleTestCase, override_settings
from django.urls import reverse

from . import delivery
from .policy import mobile_number, peer_address, verification_code


class PolicyTests(SimpleTestCase):
    def test_normalizes_only_iranian_mobile_numbers_and_decimal_digits(self):
        for phone in ("09000000001", "+989000000001", "۰۰۹۸۹۰۰۰۰۰۰۰۰۱", "٠٩٠٠٠٠٠٠٠٠١"):
            self.assertEqual(mobile_number(phone), "09000000001")
        for phone in ("+9800989000000001", "0900000000", "09 000000001", "02123456789", "09０00000001", 0):
            with self.assertRaises(ValueError):
                mobile_number(phone)
        self.assertEqual(verification_code("۰۱٢٣۴5"), "012345")
        for raw in (123456, "12345", "1234567", " 12345", "۱۲.۳۴۵", "⁰⁰⁰⁰⁰⁰"):
            with self.assertRaises(ValueError):
                verification_code(raw)

    def test_peers_are_canonical_and_not_forwarding_chains(self):
        self.assertEqual(peer_address("::ffff:127.0.0.1"), peer_address("127.0.0.1"))
        for raw in ("::1%remote", "127.0.0.1, 10.1.1.1", None, 1):
            with self.assertRaises(ValueError):
                peer_address(raw)

    @override_settings(OTP_CHANNEL="disabled")
    def test_disabled_channel_cannot_deliver_or_read(self):
        with patch("accounts.delivery.Redis") as redis:
            with self.assertRaises(delivery.Unavailable):
                delivery.deliver("09000000001", uuid4(), "000000")
            with self.assertRaises(delivery.Unavailable):
                delivery.take_local_code(uuid4())
            redis.assert_not_called()

    def test_operator_cannot_redirect_a_code_to_a_log(self):
        with patch("accounts.management.commands.localcode.take_local_code") as take:
            with self.assertRaises(CommandError):
                call_command("localcode", str(uuid4()), stdout=StringIO())
            take.assert_not_called()


@override_settings(OTP_CHANNEL="local")
class BoundaryTests(SimpleTestCase):
    def setUp(self):
        self.path = reverse("auth-challenge")

    def test_bad_requests_never_reach_delivery(self):
        with patch("accounts.service.issue") as issue:
            for raw in (
                "{}", "[]", "\u0000", '{"phone":"09000000001","purpose":"register","role":"admin"}',
                '{"phone":"09000000001","purpose":"login","purpose":"register"}',
                '{"phone":"09000000001","purpose":"admin"}', " " * 1025,
            ):
                response = self.client.post(self.path, raw, content_type="application/json")
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()["error"]["code"], "invalid_input")
                self.assertIn("no-store", response.headers["Cache-Control"])
            self.assertEqual(self.client.post(self.path, {"phone": "09000000001"}).status_code, 400)
            self.assertEqual(self.client.get(self.path).status_code, 405)
            self.assertEqual(self.client.get(reverse("account-me") + "?account_id=other").status_code, 400)
            issue.assert_not_called()

    def test_challenge_is_not_a_source_of_identity_or_privileges(self):
        data = {"phone": "09000000001", "challenge_id": str(uuid4()), "code": "123456", "client": "web"}
        for extra in ({"user_id": "victim"}, {"role": "admin"}, {"purpose": "login"}, {"client": "admin"},
                      {"code": 123456}, {"challenge_id": "bad"}):
            result = self.client.post(reverse("auth-verify"), {**data, **extra}, content_type="application/json")
            self.assertEqual(result.status_code, 400)

    def test_transport_method_and_request_id(self):
        for secure in (True, False):
            result = self.client.get(reverse("account-me"), secure=secure, REMOTE_ADDR="192.0.2.1",
                                     HTTP_X_FORWARDED_FOR="127.0.0.1")
            self.assertEqual(result.status_code, 403)
        response = self.client.get(reverse("account-me"), HTTP_X_REQUEST_ID="bad")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["request_id"], response.headers["X-Request-ID"])
        for name in ("auth-logout", "auth-verify", "auth-challenge"):
            self.assertEqual(self.client.get(reverse(name)).headers["Allow"], "POST")

    @override_settings(OTP_CHANNEL="disabled")
    def test_unconfigured_environment_fails_closed(self):
        data = {"phone": "09000000001", "purpose": "register"}
        response = self.client.post(self.path, data, secure=True, content_type="application/json")
        self.assertEqual(response.status_code, 503)
        self.assertIn("Retry-After", response.headers)
