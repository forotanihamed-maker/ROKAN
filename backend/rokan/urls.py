from django.http import JsonResponse
from django.urls import path
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from accounts import views as accounts
from accounts import member_views as members
from accounts import privacy_views as privacy
from accounts import profile
from accounts import staff_views as staff
from contracts.samples import sample_lessons
from vault import views as vault


@never_cache
@require_safe
def health(request):
    """Liveness only. No database or external provider is needed for this check."""
    return JsonResponse({"service": "rokan", "status": "ok"})


urlpatterns = [
    path("api/health/", health, name="health"),
    path("api/v1/staff/challenges/", staff.challenge, name="staff-challenge"),
    path("api/v1/staff/verify/", staff.verify, name="staff-verify"),
    path("api/v1/staff/me/", staff.me, name="staff-me"),
    path("api/v1/staff/logout/", staff.logout, name="staff-logout"),
    path("api/v1/staff/directory/", staff.directory, name="staff-directory"),
    path("api/v1/staff/access/<uuid:member_id>/", staff.change, name="staff-change"),
    path("api/v1/staff/audit/", staff.audit, name="staff-audit"),
    path("api/v1/staff/lessons/", staff.lessons, name="staff-lessons"),
    path("api/v1/staff/lessons/<uuid:lesson_id>/", staff.lesson, name="staff-lesson"),
    path("api/v1/auth/challenges/", accounts.challenge, name="auth-challenge"),
    path("api/v1/auth/verify/", accounts.verify, name="auth-verify"),
    path("api/v1/auth/sessions/", accounts.sessions, name="auth-sessions"),
    path("api/v1/auth/sessions/<uuid:session_id>/revoke/", accounts.revoke, name="auth-revoke"),
    path("api/v1/auth/logout/", accounts.logout, name="auth-logout"),
    path("api/v1/me/", accounts.me, name="account-me"),
    path("api/v1/me/privacy/", privacy.read, name="privacy-read"),
    path("api/v1/me/privacy/save/", privacy.save, name="privacy-save"),
    path("api/v1/me/deletion/challenge/", privacy.challenge, name="deletion-challenge"),
    path("api/v1/me/deletion/confirm/", privacy.confirm, name="deletion-confirm"),
    path("api/v1/me/settings/", members.settings, name="member-settings"),
    path("api/v1/me/settings/save/", members.save_settings, name="member-settings-save"),
    path("api/v1/me/reports/", members.my_reports, name="member-reports"),
    path("api/v1/me/reports/create/", members.file_report, name="member-report-create"),
    path("api/v1/admin/accounts/", members.directory, name="member-directory"),
    path("api/v1/admin/accounts/<uuid:account_id>/", members.detail, name="member-detail"),
    path("api/v1/admin/accounts/<uuid:account_id>/status/", members.change_status, name="member-status"),
    path("api/v1/admin/reports/", members.queue, name="report-queue"),
    path("api/v1/admin/reports/<uuid:report_id>/resolve/", members.resolve, name="report-resolve"),
    path("api/v1/me/fitness/", profile.read_profile, name="fitness-read"),
    path("api/v1/me/fitness/save/", profile.save_profile, name="fitness-save"),
    path("api/v1/samples/lessons/", sample_lessons, name="sample-lessons"),
    path("api/v1/files/<uuid:file_id>/link/", vault.issue_link, name="private-link"),
    path("api/v1/files/<uuid:file_id>/content/", vault.download, name="private-content"),
]
