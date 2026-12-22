from django.test import SimpleTestCase

from .staff_policy import PERMISSIONS, permits, valid_grant, valid_reason


class StaffPolicyTests(SimpleTestCase):
    def test_exact_capabilities(self):
        for action, roles in {
            "lesson.read": {"system", "coach", "editor"}, "lesson.review": {"coach"},
            "lesson.publish": {"editor"}, "ticket.handle": {"support"}, "rank.adjust": {"competition"},
            "stock.edit": {"shop"}, "payment.refund": {"finance"}, "audit.read": {"system"},
            "staff.manage": {"system"}, "role.unknown": set(),
        }.items():
            with self.subTest(operation=action):
                self.assertEqual({role for role in PERMISSIONS if permits(role, "all", action)}, roles)

    def test_scope_must_match_the_actual_resource(self):
        self.assertTrue(permits("editor", "mma", "lesson.edit", sport="mma"))
        self.assertFalse(permits("editor", "mma", "lesson.edit", sport="boxing"))
        self.assertFalse(permits("coach", "boxing", "lesson.review"))
        self.assertFalse(permits("coach", "all", "lesson.read", sport="other"))
        self.assertFalse(permits("disabled", "all", "lesson.read", sport="boxing"))
        self.assertFalse(valid_grant("finance", "boxing"))
        self.assertFalse(valid_grant([], "all"))
        self.assertTrue(valid_reason("تغییر مسئولیت تیم"))
        for value in (None, " ", "xx", "a" * 181, "x\r\nxx", "xx\u202ex"):
            self.assertFalse(valid_reason(value))
