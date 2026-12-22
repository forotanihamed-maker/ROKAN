"""Staff permissions. Scope is applied to the stored resource, never an HTTP claim."""

from datetime import timedelta

SESSION_LIFETIME = timedelta(minutes=30)
SPORTS = ("boxing", "mma", "bodybuilding")
SCOPED_ROLES = ("coach", "editor", "competition")
PERMISSIONS = {
    "system": ("staff.manage", "audit.read", "user.read", "user.suspend", "report.resolve", "quota.change",
               "message.schedule", "plan.manage", "report.read", "lesson.read"),
    "coach": ("lesson.read", "lesson.review", "food.review", "analysis.review"),
    "editor": ("lesson.read", "lesson.edit", "lesson.publish", "food.edit"),
    "support": ("user.read", "report.resolve", "ticket.handle", "order.read"),
    "competition": ("duel.read", "duel.resolve", "rank.adjust", "reward.manage"),
    "shop": ("product.edit", "stock.edit", "order.read", "order.fulfill"),
    "finance": ("payment.read", "payment.refund", "wallet.reconcile", "report.finance"),
    "disabled": (),
}
ROLES = tuple(PERMISSIONS)


def valid_grant(role, scope):
    return (isinstance(role, str) and role in PERMISSIONS
            and (scope == "all" or (role in SCOPED_ROLES and scope in SPORTS)))


def permits(role, scope, operation, *, sport=None):
    if not valid_grant(role, scope) or operation not in PERMISSIONS[role]:
        return False
    if sport is not None and sport not in SPORTS:
        return False
    return scope == "all" or scope == sport


def can_change(actor, target):
    return (permits(actor.role, actor.scope, "staff.manage")
            and actor.pk != target.pk and target.role != "system")


def valid_reason(reason):
    return (isinstance(reason, str) and 3 <= len(reason.strip()) <= 180
            and all(c.isprintable() or c == "\u200c" for c in reason))
