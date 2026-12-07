"""Role-aware dashboard and Super Admin system settings routes blueprint."""

from datetime import date
from flask import Blueprint, render_template
from flask_login import current_user

from app.models import AllocationRun, AuditLog, ExamSession, Hall, Student, Subject, User
from app.services.auth_service import admin_required, superadmin_required

dashboard_bp = Blueprint("dashboard", __name__)


def render_module_placeholder(
    module_name: str,
    phase_label: str,
    description: str,
    active_nav: str,
):
    """Render an honest protected placeholder page for upcoming phases."""
    return render_template(
        "dashboard/module_placeholder.html",
        module_name=module_name,
        phase_label=phase_label,
        description=description,
        active_nav=active_nav,
    )


@dashboard_bp.get("/")
@dashboard_bp.get("/dashboard")
@admin_required
def index():
    """Render the role-appropriate Super Admin or Admin dashboard from live DB data."""
    stats = {
        "total_students": Student.query.count(),
        "total_halls": Hall.query.count(),
        "total_subjects": Subject.query.count(),
        "total_sessions": ExamSession.query.count(),
    }

    upcoming_exams = (
        ExamSession.query.filter(ExamSession.exam_date >= date.today())
        .order_by(ExamSession.exam_date.asc(), ExamSession.start_time.asc())
        .limit(5)
        .all()
    )

    recent_allocations = (
        AllocationRun.query.order_by(AllocationRun.created_at.desc()).limit(5).all()
    )

    if current_user.is_superadmin:
        admin_stats = {
            "total_users": User.query.count(),
            "active_admins": User.query.filter_by(role="admin", is_active=True).count(),
            "active_superadmins": User.query.filter_by(role="superadmin", is_active=True).count(),
            "total_audit_logs": AuditLog.query.count(),
        }
        recent_audit_logs = (
            AuditLog.query.order_by(AuditLog.created_at.desc(), AuditLog.log_id.desc())
            .limit(5)
            .all()
        )
        return render_template(
            "dashboard/superadmin_index.html",
            stats=stats,
            admin_stats=admin_stats,
            upcoming_exams=upcoming_exams,
            recent_allocations=recent_allocations,
            recent_audit_logs=recent_audit_logs,
            active_nav="dashboard",
        )

    return render_template(
        "dashboard/index.html",
        stats=stats,
        upcoming_exams=upcoming_exams,
        recent_allocations=recent_allocations,
        active_nav="dashboard",
    )


@dashboard_bp.get("/settings")
@superadmin_required
def settings():
    """Super Admin-only system settings placeholder view."""
    return render_module_placeholder(
        module_name="System Settings",
        phase_label="Super Admin Configuration",
        description="Restricted system-wide configuration options managed exclusively by Super Administrators.",
        active_nav="settings",
    )
