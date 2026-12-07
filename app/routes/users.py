"""Super Admin-only administrator account management routes."""

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user
from flask_wtf import FlaskForm
from wtforms import EmailField, PasswordField, StringField
from wtforms.validators import DataRequired, EqualTo, Length, Optional

from app.extensions import db
from app.models import User
from app.services.auth_service import (
    create_admin_user,
    delete_admin_account,
    list_admin_users,
    superadmin_required,
    toggle_user_active,
    update_admin_details,
)

users_bp = Blueprint("users", __name__, url_prefix="/admin/users")


class CreateAdminForm(FlaskForm):
    """CSRF-protected form for creating a standard Admin account."""

    full_name = StringField(
        "Full Name",
        validators=[
            DataRequired(message="Full name is required."),
            Length(max=120, message="Full name must be 120 characters or fewer."),
        ],
    )
    username = StringField(
        "Username",
        validators=[
            DataRequired(message="Username is required."),
            Length(max=80, message="Username must be 80 characters or fewer."),
        ],
    )
    email = EmailField(
        "Email Address",
        validators=[
            DataRequired(message="Email address is required."),
            Length(max=120, message="Email must be 120 characters or fewer."),
        ],
    )
    password = PasswordField(
        "Password",
        validators=[
            DataRequired(message="Password is required."),
            Length(min=8, message="Password must be at least 8 characters long."),
        ],
    )
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[
            DataRequired(message="Please confirm the password."),
            EqualTo("password", message="Passwords must match."),
        ],
    )


class EditAdminForm(FlaskForm):
    """CSRF-protected form for editing administrator details (role is never editable here)."""

    full_name = StringField(
        "Full Name",
        validators=[
            Optional(),
            Length(max=120, message="Full name must be 120 characters or fewer."),
        ],
    )
    username = StringField(
        "Username",
        validators=[
            DataRequired(message="Username is required."),
            Length(max=80, message="Username must be 80 characters or fewer."),
        ],
    )
    email = EmailField(
        "Email Address",
        validators=[
            DataRequired(message="Email address is required."),
            Length(max=120, message="Email must be 120 characters or fewer."),
        ],
    )
    new_password = PasswordField(
        "New Password (leave blank to keep current)",
        validators=[
            Optional(),
            Length(min=8, message="New password must be at least 8 characters long."),
        ],
    )
    confirm_password = PasswordField(
        "Confirm New Password",
        validators=[
            Optional(),
            EqualTo("new_password", message="Passwords must match."),
        ],
    )


@users_bp.get("/")
@superadmin_required
def index():
    """List, search, and filter all administrator accounts."""
    search = request.args.get("q", "").strip()
    role_filter = request.args.get("role", "").strip()
    status_filter = request.args.get("status", "").strip()

    users = list_admin_users(
        search=search or None,
        role_filter=role_filter or None,
        status_filter=status_filter or None,
    )
    return render_template(
        "users/index.html",
        users=users,
        search=search,
        role_filter=role_filter,
        status_filter=status_filter,
        active_nav="users",
    )


@users_bp.route("/new", methods=["GET", "POST"])
@superadmin_required
def create():
    """Create a new standard Admin account (role is always 'admin')."""
    form = CreateAdminForm()
    if form.validate_on_submit():
        try:
            created = create_admin_user(
                username=form.username.data,
                email=form.email.data,
                password=form.password.data,
                full_name=form.full_name.data,
                actor_user=current_user,
            )
        except ValueError as exc:
            flash(str(exc), "danger")
        else:
            flash(f"Admin account '{created.username}' created successfully.", "success")
            return redirect(url_for("users.index"))

    return render_template(
        "users/form.html",
        form=form,
        target_user=None,
        active_nav="users",
    )


@users_bp.route("/<int:user_id>/edit", methods=["GET", "POST"])
@superadmin_required
def edit(user_id: int):
    """Edit an administrator's profile details without altering their role."""
    target_user = db.get_or_404(User, user_id)
    form = EditAdminForm(obj=target_user)

    if form.validate_on_submit():
        try:
            updated = update_admin_details(
                target_user_id=target_user.user_id,
                full_name=form.full_name.data,
                username=form.username.data,
                email=form.email.data,
                new_password=form.new_password.data or None,
                actor_user=current_user,
            )
        except (ValueError, PermissionError) as exc:
            flash(str(exc), "danger")
        else:
            flash(f"Updated account '{updated.username}'.", "success")
            return redirect(url_for("users.index"))

    return render_template(
        "users/form.html",
        form=form,
        target_user=target_user,
        active_nav="users",
    )


@users_bp.post("/<int:user_id>/toggle-active")
@superadmin_required
def toggle_active(user_id: int):
    """Activate or deactivate an administrator account with safety checks."""
    db.get_or_404(User, user_id)
    try:
        updated = toggle_user_active(user_id, actor_user=current_user)
    except (ValueError, PermissionError) as exc:
        flash(str(exc), "danger")
    else:
        state_word = "activated" if updated.is_active else "deactivated"
        flash(f"Account '{updated.username}' has been {state_word}.", "info")
    return redirect(url_for("users.index"))


@users_bp.post("/<int:user_id>/delete")
@superadmin_required
def delete(user_id: int):
    """Delete a standard Admin account safely (Super Admins cannot be deleted)."""
    target_user = db.get_or_404(User, user_id)
    username = target_user.username
    try:
        delete_admin_account(user_id, actor_user=current_user)
    except (ValueError, PermissionError) as exc:
        flash(str(exc), "danger")
    else:
        flash(f"Admin account '{username}' deleted.", "info")
    return redirect(url_for("users.index"))
