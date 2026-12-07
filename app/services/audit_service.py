"""Audit logging service for recording administrative and security activities."""

from flask_login import current_user
from sqlalchemy import or_

from app.extensions import db
from app.models.audit import AuditLog


def record_audit_event(
    action: str,
    description: str,
    user_id: int | None = None,
    actor_username: str | None = None,
    commit: bool = True,
) -> AuditLog:
    """Persist an audit log entry without storing passwords or secrets."""
    resolved_user_id = user_id
    resolved_username = actor_username

    if resolved_user_id is None and current_user and getattr(current_user, "is_authenticated", False):
        resolved_user_id = getattr(current_user, "user_id", None)
        if not resolved_username:
            resolved_username = getattr(current_user, "username", None)

    entry = AuditLog(
        user_id=resolved_user_id,
        actor_username=(resolved_username or "system")[:80],
        action=(action or "EVENT").strip().upper()[:80],
        description=(description or "").strip()[:500],
    )
    db.session.add(entry)
    if commit:
        db.session.commit()
    return entry


def list_audit_logs(
    search: str | None = None,
    action_filter: str | None = None,
    limit: int = 200,
) -> list[AuditLog]:
    """Return audit log entries ordered newest first with optional search/action filters."""
    query = AuditLog.query

    clean_search = (search or "").strip()
    if clean_search:
        pattern = f"%{clean_search}%"
        query = query.filter(
            or_(
                AuditLog.action.ilike(pattern),
                AuditLog.description.ilike(pattern),
                AuditLog.actor_username.ilike(pattern),
            )
        )

    clean_action = (action_filter or "").strip()
    if clean_action:
        query = query.filter(AuditLog.action == clean_action)

    return query.order_by(AuditLog.created_at.desc(), AuditLog.log_id.desc()).limit(limit).all()


def get_distinct_audit_actions() -> list[str]:
    """Return sorted distinct audit action names recorded in the database."""
    rows = db.session.query(AuditLog.action).distinct().order_by(AuditLog.action.asc()).all()
    return [row[0] for row in rows if row[0]]
