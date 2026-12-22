from django.test import SimpleTestCase

from .member_policy import PREFERENCES, clean_text, decision, preferences, transition_allowed
from .staff_policy import PERMISSIONS, permits


class MemberRulesTests(SimpleTestCase):
    def test_search_rejects_control_characters_before_database_lookup(self):
        from .member_views import _search

        for query in ("bad\x00term", "text\u202e", None, "a" * 81):
            with self.assertRaises(ValueError):
                _search(query)

    def test_staff_boundaries(self):
        for op, expected in (("user.read", {"system", "support"}), ("report.resolve", {"system", "support"}),
                             ("user.suspend", {"system"}), ("staff.manage", {"system"})):
            self.assertEqual({r for r in PERMISSIONS if permits(r, "all", op)}, expected)

    def test_no_reopening_closed_accounts_or_implicit_suspension(self):
        for before in ("active", "suspended", "closed"):
            for after in ("active", "suspended", "closed", "confirmed", "dismissed"):
                self.assertEqual(transition_allowed(before, after), {before, after} == {"active", "suspended"})
        self.assertEqual(decision("confirmed", "  بررسی شواهد  "), "بررسی شواهد")
        for value, reason in (("active", "test"), ("confirmed", "  "), ("open", "test"), ([], "test")):
            with self.assertRaises(ValueError):
                decision(value, reason)

    def test_preferences_are_strict_and_do_not_accept_roles(self):
        options = dict.fromkeys(PREFERENCES, False)
        self.assertEqual(preferences(0, " کاربر ", options)["display_name"], "کاربر")
        for value in (None, {}, {**options, "role": "system"}, {**options, "results": 1}):
            with self.assertRaises(ValueError):
                preferences(0, "کاربر", value)
        for version in (-1, True, 2 ** 31):
            with self.assertRaises(ValueError):
                preferences(version, "کاربر", options)
        for text in ("ab\u202ecd", "x\r\ny", " ", "a" * 501, None):
            with self.assertRaises(ValueError):
                clean_text(text, 2, 500)
