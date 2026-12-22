from itertools import product

from django.test import SimpleTestCase
from .privacy import CHOICES, options, permits


class MediaPolicyTests(SimpleTestCase):
    def test_explicit_decisions_and_dependencies(self):
        self.assertFalse(any(options(None).values()))
        for flags in product((False, True), repeat=4):
            choices = dict(zip(CHOICES, flags))
            camera, storage, upload, reuse = flags
            self.assertEqual(permits(choices, "camera"), camera)
            self.assertEqual(permits(choices, "storage"), storage)
            self.assertEqual(permits(choices, "upload"), storage and upload)
            self.assertEqual(permits(choices, "reuse"), storage and upload and reuse)
            self.assertFalse(permits(choices, "other"))
        self.assertFalse(permits({"camera": 1}, "camera"))
