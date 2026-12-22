import base64
from decimal import Decimal
import json
from pathlib import Path
import zlib

from django.test import SimpleTestCase

from . import fitness


class FitnessTests(SimpleTestCase):
    values = {"age": 30, "height_cm": 180, "weight_kg": "80", "goal": "lose",
              "level": "advanced", "location": "gym", "experience_months": 0,
              "days": ["fri", "sun"], "equipment": []}

    def test_selects_match_the_clients(self):
        path = Path(__file__).resolve().parents[2] / "apps/mobile/assets/fitness.fa.json"
        choices = json.loads(path.read_text(encoding="utf-8"))
        for key, values in (("goal", fitness.GOALS), ("level", fitness.LEVELS), ("location", fitness.LOCATIONS),
                            ("days", fitness.DAYS), ("equipment", fitness.EQUIPMENT)):
            self.assertEqual(tuple(choices[key]), values)
        data, errors = fitness.validated(self.values, "keep")
        self.assertEqual(errors, {})
        self.assertEqual(data["weight_kg"], Decimal("80.0"))
        self.assertNotIn("photo", data)
        self.assertEqual(fitness.unpack(data["days"], fitness.DAYS), ["sun", "fri"])
        self.assertEqual(data["equipment"], 0)

    def test_rejects_bad_fields(self):
        for key, cases in {"age": [True, 121, -1], "height_cm": [49, 251], "experience_months": [361, 0.1],
                           "weight_kg": [78, "NaN", "4e2", "۸۰", "400.1", "9", "74.03"],
                           "days": [[], ["sat", "sat"], [{}], "sun"], "equipment": [None, ["unknown"]],
                           "goal": [None], "location": ["unknown"], "level": [[]]}.items():
            for value in cases:
                with self.subTest(field=key, value=value):
                    result, errors = fitness.validated({**self.values, key: value}, None)
                    self.assertIsNone(result)
                    self.assertIn(key, errors)
        self.assertIn("profile", fitness.validated({**self.values, "id": 2}, None)[1])

    def test_exact_pixel_length_and_clean_png(self):
        pixels = bytes(range(256)) * 400
        encoded = base64.b64encode(pixels).decode()
        for bad in [True, "data:image/jpeg", "!" * len(encoded), base64.b64encode(pixels + b"x").decode()]:
            self.assertIn("photo", fitness.validated(self.values, bad)[1])
        fields, _ = fitness.validated(self.values, encoded)
        image = base64.b64decode(fitness.photo_png(fields["photo"]))
        self.assertTrue(image.startswith(b"\x89PNG\r\n\x1a\n"))
        rows = zlib.decompress(image[41:-16])
        self.assertEqual(pixels, b"".join(rows[i+1:i+641] for i in range(0, len(rows), 641)))
        self.assertIsNone(fitness.photo_png(None))
