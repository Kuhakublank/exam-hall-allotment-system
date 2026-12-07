"""Unit tests for RBAC CLI commands, role constraints, safeguards, and audit logs."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.models import AuditLog, User
from app.services.auth_service import (
    create_admin_user,
    create_initial_superadmin,
    delete_admin_account,
    toggle_user_active,
    update_admin_details,
)


def test_create_superadmin_cli_and_duplicate_initial_prevention(app):
    """CLI create-superadmin creates initial Super Admin and blocks creating a second one."""
    runner = app.test_cli_runner()
    first = runner.invoke(
        args=[
            "create-superadmin",
            "--full-name",
            "Chief Coordinator",
            "--username",
            "super_one",
            "--email",
            "super@university.edu",
            "--password",
            "SuperPass#2026",
        ]
    )
    assert first.exit_code == 0
    assert "Created Super Admin 'super_one'" in first.output

    sa_user = User.query.filter_by(email="super@university.edu").one()
    assert sa_user.role == "superadmin"
    assert sa_user.full_name == "Chief Coordinator"
    assert sa_user.password_hash != "SuperPass#2026"

    # Second initial Super Admin must be rejected
    second = runner.invoke(
        args=[
            "create-superadmin",
            "--username",
            "super_two",
            "--email",
            "super2@university.edu",
            "--password",
            "SuperPass#2026",
        ]
    )
    assert second.exit_code != 0
    assert "already exists" in second.output
    assert User.query.filter_by(role="superadmin").count() == 1


def test_promote_superadmin_cli(app):
    """CLI promote-superadmin safely upgrades an existing active Admin."""
    runner = app.test_cli_runner()
    create_admin_user("staff1", "staff1@university.edu", "StaffPass#2026", full_name="Staff One")

    res = runner.invoke(args=["promote-superadmin", "--email", "staff1@university.edu"])
    assert res.exit_code == 0
    assert "Promoted 'staff1'" in res.output

    promoted = User.query.filter_by(email="staff1@university.edu").one()
    assert promoted.role == "superadmin"


def test_database_check_constraint_rejects_invalid_roles(db_session):
    """Both SQLAlchemy validator and DB CHECK constraint reject invalid roles."""
    with pytest.raises(ValueError, match="Invalid role"):
        User(username="badrole", email="bad@test.edu", password_hash="x", role="guest")

    # Even bypassing ORM @validates via raw SQL must be rejected by ck_user_role_valid
    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO users (username, email, password_hash, role, is_active, created_at) "
                "VALUES ('rawbad', 'raw@test.edu', 'hash', 'invalidrole', 1, CURRENT_TIMESTAMP)"
            )
        )
        db_session.commit()
    db_session.rollback()


def test_superadmin_safeguards_and_audit_log_records(db_session):
    """Prevent self-deactivation, last active Super Admin removal, and log actions cleanly."""
    sa = create_initial_superadmin("root_sa", "root@test.edu", "RootPass#2026", full_name="Root SA")
    admin = create_admin_user("jr_admin", "jr@test.edu", "AdminPass#2026", full_name="Junior Admin", actor_user=sa)

    # Cannot deactivate self
    with pytest.raises(ValueError, match="cannot deactivate your own"):
        toggle_user_active(sa.user_id, actor_user=sa)

    # Second Super Admin cannot deactivate the last active Super Admin if only one is active
    sa2 = create_admin_user("backup_sa", "sa2@test.edu", "BackupPass#2026", actor_user=sa)
    sa2.role = "superadmin"
    db_session.commit()
    toggle_user_active(sa2.user_id, actor_user=sa)  # sa2 is now inactive; sa is last active

    with pytest.raises(ValueError, match="last active Super Admin"):
        toggle_user_active(sa.user_id, actor_user=sa2)

    # Super Admin cannot be deleted via Admin Management
    with pytest.raises(ValueError, match="cannot be deleted"):
        delete_admin_account(sa2.user_id, actor_user=sa)

    # Admin can be updated without changing role, then deactivated and deleted safely
    updated = update_admin_details(
        admin.user_id, "Junior Admin Updated", "jr_admin", "jr@test.edu", actor_user=sa
    )
    assert updated.role == "admin"

    toggle_user_active(admin.user_id, actor_user=sa)
    assert admin.is_active is False

    delete_admin_account(admin.user_id, actor_user=sa)
    assert db_session.get(User, admin.user_id) is None

    # Verify audit logs recorded actions without storing plaintext passwords
    logs = AuditLog.query.all()
    actions = {log.action for log in logs}
    assert {"SUPERADMIN_CREATED", "ADMIN_CREATED", "ADMIN_UPDATED", "ADMIN_DEACTIVATED", "ADMIN_DELETED"}.issubset(actions)
    for log in logs:
        assert "RootPass#2026" not in log.description
        assert "AdminPass#2026" not in log.description
