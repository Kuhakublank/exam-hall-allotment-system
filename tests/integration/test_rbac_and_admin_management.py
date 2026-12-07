"""Integration tests for RBAC dashboards, Admin Management UI, escalation prevention, and Audit Logs."""

import re

from app.models import AuditLog, User
from app.services.auth_service import create_admin_user, create_initial_superadmin


def _extract_csrf_token(html: str) -> str:
    """Extract CSRF token from HTML form."""
    match = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', html)
    assert match is not None, "Expected CSRF token in form HTML"
    return match.group(1)


def _login(client, email: str, password: str):
    """Submit credentials through /auth/login."""
    page = client.get("/auth/login")
    token = _extract_csrf_token(page.get_data(as_text=True))
    return client.post(
        "/auth/login",
        data={"csrf_token": token, "email": email, "password": password},
        follow_redirects=False,
    )


def test_role_based_dashboards_and_inactive_login_rejection(client, db_session):
    """Super Admin and Admin see tailored dashboards; inactive users cannot log in."""
    create_initial_superadmin("sa_boss", "sa@test.edu", "SuperPass#2026", full_name="Super Boss")
    inactive = create_admin_user("disabled_u", "disabled@test.edu", "AdminPass#2026")
    inactive.is_active = False
    db_session.commit()

    # Inactive account login rejected with uniform error
    bad = _login(client, "disabled@test.edu", "AdminPass#2026")
    assert bad.status_code == 401
    assert "Invalid email or password." in bad.get_data(as_text=True)

    # Super Admin dashboard shows User Management, Audit Logs, and System Settings
    _login(client, "sa@test.edu", "SuperPass#2026")
    sa_dash = client.get("/dashboard").get_data(as_text=True)
    assert "Super Admin Dashboard" in sa_dash
    assert "User Management" in sa_dash
    assert "Audit Logs" in sa_dash
    assert "System Settings" in sa_dash

    # Logout and login as active Admin
    tok = _extract_csrf_token(sa_dash)
    client.post("/auth/logout", data={"csrf_token": tok})

    create_admin_user("op_staff", "staff@test.edu", "StaffPass#2026", full_name="Staff User")
    _login(client, "staff@test.edu", "StaffPass#2026")
    ad_dash = client.get("/dashboard").get_data(as_text=True)
    assert "Administration Dashboard" in ad_dash
    assert "Super Admin Dashboard" not in ad_dash
    assert "/admin/users/" not in ad_dash
    assert "/admin/audit-logs/" not in ad_dash


def test_superadmin_admin_management_and_escalation_prevention(client, db_session):
    """Super Admin manages Admins; manipulated role payloads cannot create/promote Super Admins."""
    sa = create_initial_superadmin("sa_main", "samain@test.edu", "SuperPass#2026", full_name="Main SA")
    _login(client, "samain@test.edu", "SuperPass#2026")

    # Attempt privilege escalation via manipulated POST 'role=superadmin' on /admin/users/new
    new_page = client.get("/admin/users/new")
    token = _extract_csrf_token(new_page.get_data(as_text=True))
    create_resp = client.post(
        "/admin/users/new",
        data={
            "csrf_token": token,
            "full_name": "Intern Staff",
            "username": "intern1",
            "email": "intern1@test.edu",
            "password": "InternPass#2026",
            "confirm_password": "InternPass#2026",
            "role": "superadmin",  # Attempted injection must be ignored
        },
        follow_redirects=True,
    )
    assert create_resp.status_code == 200
    assert "Admin account &#39;intern1&#39; created successfully." in create_resp.get_data(as_text=True)

    created = User.query.filter_by(username="intern1").one()
    assert created.role == "admin"
    assert created.full_name == "Intern Staff"

    # Attempt role escalation via manipulated POST 'role=superadmin' on edit
    edit_page = client.get(f"/admin/users/{created.user_id}/edit")
    edit_token = _extract_csrf_token(edit_page.get_data(as_text=True))
    client.post(
        f"/admin/users/{created.user_id}/edit",
        data={
            "csrf_token": edit_token,
            "full_name": "Intern Staff Renamed",
            "username": "intern1",
            "email": "intern1@test.edu",
            "role": "superadmin",
        },
        follow_redirects=True,
    )
    db_session.refresh(created)
    assert created.role == "admin"
    assert created.full_name == "Intern Staff Renamed"

    # Super Admin cannot deactivate self via POST route
    list_html = client.get("/admin/users/").get_data(as_text=True)
    list_token = _extract_csrf_token(list_html)
    self_deact = client.post(
        f"/admin/users/{sa.user_id}/toggle-active",
        data={"csrf_token": list_token},
        follow_redirects=True,
    )
    assert "cannot deactivate your own" in self_deact.get_data(as_text=True)
    db_session.refresh(sa)
    assert sa.is_active is True

    # Super Admin can deactivate and then delete the Admin account
    client.post(
        f"/admin/users/{created.user_id}/toggle-active",
        data={"csrf_token": list_token},
    )
    db_session.refresh(created)
    assert created.is_active is False

    client.post(
        f"/admin/users/{created.user_id}/delete",
        data={"csrf_token": list_token},
    )
    assert db_session.get(User, created.user_id) is None

    # Audit log page records the actions cleanly for Super Admin
    audit_resp = client.get("/admin/audit-logs/")
    audit_html = audit_resp.get_data(as_text=True)
    assert audit_resp.status_code == 200
    assert "ADMIN_CREATED" in audit_html
    assert "ADMIN_DEACTIVATED" in audit_html
    assert "ADMIN_DELETED" in audit_html


def test_admin_blocked_from_all_superadmin_endpoints(client, db_session):
    """Admins receive 403 Forbidden on all Super Admin GET and POST routes."""
    sa = create_initial_superadmin("sa_guard", "saguard@test.edu", "SuperPass#2026")
    ad = create_admin_user("normal_ad", "normal@test.edu", "AdminPass#2026", actor_user=sa)

    _login(client, "normal@test.edu", "AdminPass#2026")

    for get_path in (
        "/admin/users/",
        "/admin/users/new",
        f"/admin/users/{sa.user_id}/edit",
        f"/admin/users/{ad.user_id}/edit",
        "/admin/audit-logs/",
        "/settings",
    ):
        assert client.get(get_path).status_code == 403

    # Grab CSRF token from an operational page (e.g. /students/new) to verify backend role check (not just CSRF)
    csrf_tok = _extract_csrf_token(client.get("/students/new").get_data(as_text=True))

    assert client.post(
        "/admin/users/new",
        data={
            "csrf_token": csrf_tok,
            "full_name": "Hacker",
            "username": "hacker",
            "email": "h@test.edu",
            "password": "Password123",
            "confirm_password": "Password123",
        },
    ).status_code == 403

    assert client.post(
        f"/admin/users/{sa.user_id}/toggle-active",
        data={"csrf_token": csrf_tok},
    ).status_code == 403

    assert client.post(
        f"/admin/users/{sa.user_id}/delete",
        data={"csrf_token": csrf_tok},
    ).status_code == 403

    assert User.query.count() == 2
    assert AuditLog.query.filter_by(action="ADMIN_DELETED").first() is None
