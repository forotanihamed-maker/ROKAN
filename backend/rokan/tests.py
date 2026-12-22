from django.test import SimpleTestCase
from django.urls import reverse


class HealthTests(SimpleTestCase):
    def test_contract(self):
        self.assertEqual(reverse("health"), "/api/health/")
        response = self.client.get("/api/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"service": "rokan", "status": "ok"})
        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_read_only(self):
        self.assertEqual(self.client.head("/api/health/").content, b"")
        for method in ("post", "put", "patch", "delete"):
            with self.subTest(method=method):
                self.assertEqual(getattr(self.client, method)("/api/health/").status_code, 405)

    def test_rejects_untrusted_host(self):
        response = self.client.get("/api/health/", HTTP_HOST="untrusted.invalid")
        self.assertEqual(response.status_code, 400)
