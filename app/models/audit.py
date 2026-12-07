"""AuditLog model for recording administrative actions without storing secrets."""

from datetime import datetime, timezone

from app.extensions import db


class AuditLog(db.Model):
    """Immutable audit trail entry for administrative and security actions."""

    __tablename__ = "audit_logs"

    log_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.user_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    actor_username = db.Column(db.String(80), nullable=True)
    action = db.Column(db.String(80), nullable=False, index=True)
    description = db.Column(db.String(500), nullable=False)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    user = db.relationship("User")

    def __repr__(self) -> str:
        return f"<AuditLog {self.log_id} {self.action} by user={self.user_id}>"
