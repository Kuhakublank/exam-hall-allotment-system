"""Super Admin-only audit log viewing routes."""

from flask import Blueprint, render_template, request

from app.services.audit_service import get_distinct_audit_actions, list_audit_logs
from app.services.auth_service import superadmin_required

audit_bp = Blueprint("audit", __name__, url_prefix="/admin/audit-logs")


@audit_bp.get("/")
@superadmin_required
def index():
    """Display searchable, filterable administrative audit logs to Super Admins."""
    search = request.args.get("q", "").strip()
    action_filter = request.args.get("action", "").strip()

    logs = list_audit_logs(search=search or None, action_filter=action_filter or None)
    actions = get_distinct_audit_actions()

    return render_template(
        "audit/index.html",
        logs=logs,
        actions=actions,
        search=search,
        action_filter=action_filter,
        active_nav="audit",
    )
