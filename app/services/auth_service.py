"""Authentication, role-based access control (RBAC), and admin management service."""

from functools import wraps
from urllib.parse import urljoin, urlparse
from flask import abort, request
from flask_login import current_user, login_required
from sqlalchemy import func, or_

from app.extensions import db
from app.models.user import VALID_USER_ROLES, User
from app.services.audit_service import record_audit_event


def normalize_email(email: str | None) -> str:
    """Normalize an email address for consistent lookup and storage."""
    return (email or "").strip().lower()


def authenticate_admin(email: str, password: str) -> User | None:
    """Verify email and password for an active Super Admin or Admin account.

    Returns the User on success or None on any failure without revealing
    whether the email address exists.
    """
    normalized_email = normalize_email(email)
    if not normalized_email or not password:
        return None

    user = User.query.filter(func.lower(User.email) == normalized_email).first()
    if user is None:
        return None
    if not user.is_active or user.role not in VALID_USER_ROLES:
        return None
    if not user.check_password(password):
        return None
    return user


def _validate_user_fields(
    username: str,
    email: str,
    password: str | None,
    full_name: str | None = None,
    exclude_user_id: int | None = None,
    require_password: bool = True,
) -> tuple[str | None, str, str]:
    """Validate and normalize administrator account inputs."""
    clean_full_name = (full_name or "").strip() or None
    clean_username = (username or "").strip()
    clean_email = normalize_email(email)

    if clean_full_name and len(clean_full_name) > 120:
        raise ValueError("Full name must be 120 characters or fewer.")
    if not clean_username:
        raise ValueError("Administrator username is required.")
    if len(clean_username) > 80:
        raise ValueError("Username must be 80 characters or fewer.")
    if not clean_email or "@" not in clean_email or "." not in clean_email.split("@")[-1]:
        raise ValueError("A valid administrator email address is required.")
    if len(clean_email) > 120:
        raise ValueError("Email must be 120 characters or fewer.")

    if require_password or (password is not None and password != ""):
        if not password or len(password) < 8:
            raise ValueError("Password must be at least 8 characters long.")

    email_q = User.query.filter(func.lower(User.email) == clean_email)
    if exclude_user_id is not None:
        email_q = email_q.filter(User.user_id != exclude_user_id)
    if email_q.first() is not None:
        raise ValueError(f"An account with email '{clean_email}' already exists.")

    user_q = User.query.filter(func.lower(User.username) == clean_username.lower())
    if exclude_user_id is not None:
        user_q = user_q.filter(User.user_id != exclude_user_id)
    if user_q.first() is not None:
        raise ValueError(f"An account with username '{clean_username}' already exists.")

    return clean_full_name, clean_username, clean_email


def create_user_account(
    username: str,
    email: str,
    password: str,
    role: str = "admin",
    full_name: str | None = None,
    actor_user: User | None = None,
) -> User:
    """Create and persist a user with a validated role and hashed password."""
    clean_role = (role or "").strip().lower()
    if clean_role not in VALID_USER_ROLES:
        raise ValueError(
            f"Invalid role '{role}'. Allowed roles are: {', '.join(VALID_USER_ROLES)}."
        )

    clean_full_name, clean_username, clean_email = _validate_user_fields(
        username=username,
        email=email,
        password=password,
        full_name=full_name,
        require_password=True,
    )

    user = User(
        full_name=clean_full_name,
        username=clean_username,
        email=clean_email,
        role=clean_role,
        is_active=True,
    )
    user.set_password(password)
    db.session.add(user)
    db.session.flush()

    actor_id = actor_user.user_id if actor_user else user.user_id
    actor_name = actor_user.username if actor_user else user.username
    action = "SUPERADMIN_CREATED" if clean_role == "superadmin" else "ADMIN_CREATED"
    record_audit_event(
        action=action,
        description=f"Created {clean_role} account '{user.username}' ({user.email}).",
        user_id=actor_id,
        actor_username=actor_name,
        commit=False,
    )
    db.session.commit()
    return user


def create_admin_user(
    username: str,
    email: str,
    password: str,
    full_name: str | None = None,
    actor_user: User | None = None,
) -> User:
    """Create and persist a standard Admin account (role is always 'admin')."""
    return create_user_account(
        username=username,
        email=email,
        password=password,
        role="admin",
        full_name=full_name,
        actor_user=actor_user,
    )


def create_initial_superadmin(
    username: str,
    email: str,
    password: str,
    full_name: str | None = None,
) -> User:
    """Create the initial Super Admin account if none exists yet."""
    if User.query.filter_by(role="superadmin").first() is not None:
        raise ValueError(
            "An initial Super Admin account already exists. "
            "Use 'promote-superadmin' to promote an existing administrator if needed."
        )
    return create_user_account(
        username=username,
        email=email,
        password=password,
        role="superadmin",
        full_name=full_name,
    )


def promote_admin_to_superadmin(email: str) -> User:
    """Promote an existing active administrator account to Super Admin."""
    clean_email = normalize_email(email)
    if not clean_email:
        raise ValueError("Administrator email is required.")

    user = User.query.filter(func.lower(User.email) == clean_email).first()
    if user is None:
        raise ValueError(f"No user found with email '{clean_email}'.")
    if not user.is_active:
        raise ValueError("Cannot promote an inactive account to Super Admin.")
    if user.role == "superadmin":
        raise ValueError(f"User '{user.username}' is already a Super Admin.")

    user.role = "superadmin"
    record_audit_event(
        action="ADMIN_PROMOTED",
        description=f"Promoted '{user.username}' ({user.email}) to superadmin.",
        user_id=user.user_id,
        actor_username="cli",
        commit=False,
    )
    db.session.commit()
    return user


def list_admin_users(
    search: str | None = None,
    role_filter: str | None = None,
    status_filter: str | None = None,
) -> list[User]:
    """Return administrator accounts filtered by search, role, and active status."""
    query = User.query

    clean_search = (search or "").strip()
    if clean_search:
        pattern = f"%{clean_search}%"
        query = query.filter(
            or_(
                User.username.ilike(pattern),
                User.email.ilike(pattern),
                User.full_name.ilike(pattern),
            )
        )

    clean_role = (role_filter or "").strip().lower()
    if clean_role in VALID_USER_ROLES:
        query = query.filter(User.role == clean_role)

    clean_status = (status_filter or "").strip().lower()
    if clean_status == "active":
        query = query.filter(User.is_active.is_(True))
    elif clean_status == "inactive":
        query = query.filter(User.is_active.is_(False))

    return query.order_by(User.role.desc(), User.created_at.asc(), User.user_id.asc()).all()


def count_active_superadmins() -> int:
    """Return the count of currently active Super Admin accounts."""
    return User.query.filter_by(role="superadmin", is_active=True).count()


def update_admin_details(
    target_user_id: int,
    full_name: str | None,
    username: str,
    email: str,
    new_password: str | None = None,
    actor_user: User | None = None,
) -> User:
    """Update an administrator's profile fields without ever altering their role."""
    if actor_user is not None and not actor_user.is_superadmin:
        raise PermissionError("Only Super Admins can edit administrator accounts.")

    target = db.session.get(User, target_user_id)
    if target is None:
        raise ValueError("Administrator account not found.")

    clean_full_name, clean_username, clean_email = _validate_user_fields(
        username=username,
        email=email,
        password=new_password,
        full_name=full_name,
        exclude_user_id=target.user_id,
        require_password=False,
    )

    target.full_name = clean_full_name
    target.username = clean_username
    target.email = clean_email
    if new_password:
        target.set_password(new_password)

    record_audit_event(
        action="ADMIN_UPDATED",
        description=f"Updated account details for '{target.username}' ({target.email}).",
        user_id=actor_user.user_id if actor_user else None,
        actor_username=actor_user.username if actor_user else "system",
        commit=False,
    )
    db.session.commit()
    return target


def toggle_user_active(target_user_id: int, actor_user: User) -> User:
    """Activate or deactivate an administrator while enforcing Super Admin safeguards."""
    if actor_user is None or not actor_user.is_superadmin:
        raise PermissionError("Only Super Admins can change account activation status.")

    target = db.session.get(User, target_user_id)
    if target is None:
        raise ValueError("Administrator account not found.")

    if target.user_id == actor_user.user_id:
        raise ValueError("You cannot deactivate your own currently logged-in account.")

    if target.role == "superadmin" and target.is_active and count_active_superadmins() <= 1:
        raise ValueError("Cannot deactivate the last active Super Admin account.")

    target.is_active = not target.is_active
    action = "ADMIN_ACTIVATED" if target.is_active else "ADMIN_DEACTIVATED"
    verb = "Activated" if target.is_active else "Deactivated"

    record_audit_event(
        action=action,
        description=f"{verb} {target.role} account '{target.username}' ({target.email}).",
        user_id=actor_user.user_id,
        actor_username=actor_user.username,
        commit=False,
    )
    db.session.commit()
    return target


def delete_admin_account(target_user_id: int, actor_user: User) -> None:
    """Safely delete an Admin account while protecting Super Admins and self."""
    if actor_user is None or not actor_user.is_superadmin:
        raise PermissionError("Only Super Admins can delete administrator accounts.")

    target = db.session.get(User, target_user_id)
    if target is None:
        raise ValueError("Administrator account not found.")

    if target.user_id == actor_user.user_id:
        raise ValueError("You cannot delete your own currently logged-in account.")

    if target.role == "superadmin":
        raise ValueError("Super Admin accounts cannot be deleted through Admin Management.")

    target_username = target.username
    target_email = target.email
    db.session.delete(target)
    record_audit_event(
        action="ADMIN_DELETED",
        description=f"Deleted admin account '{target_username}' ({target_email}).",
        user_id=actor_user.user_id,
        actor_username=actor_user.username,
        commit=False,
    )
    db.session.commit()


def admin_required(view_func):
    """Protect an operational route for active Super Admin and Admin users."""

    @wraps(view_func)
    @login_required
    def wrapped_view(*args, **kwargs):
        if (
            not current_user.is_active
            or getattr(current_user, "role", None) not in VALID_USER_ROLES
        ):
            abort(403)
        return view_func(*args, **kwargs)

    return wrapped_view


def superadmin_required(view_func):
    """Protect a restricted route so only active Super Admin users can access it."""

    @wraps(view_func)
    @login_required
    def wrapped_view(*args, **kwargs):
        if not current_user.is_active or getattr(current_user, "role", None) != "superadmin":
            abort(403)
        return view_func(*args, **kwargs)

    return wrapped_view


def is_safe_redirect_url(target: str | None) -> bool:
    """Return True only when target points back to the same host safely."""
    if not target:
        return False
    ref_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, target))
    return test_url.scheme in ("http", "https") and ref_url.netloc == test_url.netloc
