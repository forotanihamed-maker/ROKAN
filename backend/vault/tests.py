from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from django.test import SimpleTestCase
from django.urls import reverse

from .models import PrivateFile


class PrivateFilesTests(SimpleTestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.owner = uuid4()
        self.item = PrivateFile(owner_id=self.owner, size=6, sha256=sha256(b"sample").hexdigest())
        self.path = reverse("private-link", args=[self.item.pk])
        self.actor = {"rokan.actor": self.owner}
        self.enterContext(self.settings(PRIVATE_FILE_ROOT=str(self.root)))
        self.lookup = self.enterContext(patch.object(PrivateFile.objects, "filter"))
        self.lookup.return_value.first.return_value = self.item

    def test_denies_http_and_caller_supplied_identity_headers(self):
        self.assertEqual(self.client.get(self.path, **self.actor).status_code, 404)
        forged = self.client.get(self.path, secure=True, HTTP_ROKAN_ACTOR=str(self.owner),
                                 HTTP_X_USER_ID=str(self.owner))
        self.assertEqual(forged.status_code, 404)
        self.lookup.assert_not_called()

    def test_five_minute_lifetime_rechecks_owner_and_revocation(self):
        (self.root / self.item.pk.hex).write_bytes(b"sample")
        with patch("django.core.signing.time.time", return_value=2000000000):
            data = self.client.get(self.path, secure=True, **self.actor).json()["data"]
        self.assertEqual(data["expires_in"], 300)
        url = data["url"]
        self.assertNotIn(str(self.owner), url)
        self.assertNotIn(self.item.sha256, url)
        with patch("django.core.signing.time.time", return_value=2000000299):
            response = self.client.get(url, secure=True, **self.actor)
            self.assertEqual(b"".join(response.streaming_content), b"sample")
            self.assertIn("no-store", response.headers["Cache-Control"])
            self.assertEqual(response.headers["Referrer-Policy"], "no-referrer")
        self.lookup.assert_called_with(pk=self.item.pk, owner_id=self.owner, revoked_at__isnull=True)
        with patch("django.core.signing.time.time", return_value=2000000301):
            self.assertEqual(self.client.get(url, secure=True, **self.actor).status_code, 404)
        self.assertEqual(self.lookup.call_count, 3)

    def test_missing_blob_and_write_methods_are_not_exposed(self):
        link = self.client.get(self.path, secure=True, **self.actor).json()["data"]["url"]
        self.assertEqual(self.client.get(link, secure=True, **self.actor).status_code, 404)
        self.assertEqual(self.client.post(self.path, secure=True, **self.actor).status_code, 405)
        self.assertEqual(self.client.post(link, secure=True, **self.actor).status_code, 405)
