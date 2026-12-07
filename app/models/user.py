"""User model for role-based administrator authentication and access control."""

from datetime import datetime, timezone
from flask_login import UserMixin
from sqlalchemy.orm import validates
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db

VALID_USER_ROLES = ("superadmin", "admin")


class User(UserMixin, db.Model):
    """Authorized system user (Super Admin or Admin)."""

    __tablename__ = "users"

    user_id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(30), nullable=False, default="admin")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        db.CheckConstraint(
            "role IN ('superadmin', 'admin')",
            name="ck_user_role_valid",
        ),
    )

    @validates("role")
    def _validate_role(self, _key: str, value: str) -> str:
        """Reject any role outside ('superadmin', 'admin')."""
        clean = (value or "").strip().lower()
        if clean not in VALID_USER_ROLES:
            raise ValueError(
                f"Invalid role '{value}'. Allowed roles are: {', '.join(VALID_USER_ROLES)}."
            )
        return clean

    @property
    def is_superadmin(self) -> bool:
        """Return True if this user has the Super Admin role."""
        return self.role == "superadmin"

    @property
    def display_name(self) -> str:
        """Return full_name if present, otherwise username."""
        return self.full_name or self.username

    def get_id(self) -> str:
        """Return the string primary key expected by Flask-Login."""
        return str(self.user_id)

    def set_password(self, password: str) -> None:
        """Hash and store a plaintext password."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        """Verify a plaintext password against the stored hash."""
        return check_password_hash(self.password_hash, password)

    def __repr__(self) -> str:
        return f"<User {self.username} ({self.role})>"
