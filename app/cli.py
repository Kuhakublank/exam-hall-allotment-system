"""Flask CLI commands for secure Super Admin and Admin setup."""

import os
import click
from flask import Flask
from flask.cli import with_appcontext

from app.services.auth_service import (
    create_admin_user,
    create_initial_superadmin,
    promote_admin_to_superadmin,
)


@click.command("create-admin")
@click.option("--full-name", default=None, help="Admin full name (optional).")
@click.option("--username", default=None, help="Admin username (or set ADMIN_USERNAME).")
@click.option("--email", default=None, help="Admin email (or set ADMIN_EMAIL).")
@click.option("--password", default=None, help="Admin password (or set ADMIN_PASSWORD).")
@with_appcontext
def create_admin_command(
    full_name: str | None,
    username: str | None,
    email: str | None,
    password: str | None,
) -> None:
    """Create a standard administrator account securely without hardcoded defaults."""
    resolved_username = username or os.environ.get("ADMIN_USERNAME")
    resolved_email = email or os.environ.get("ADMIN_EMAIL")
    resolved_password = password or os.environ.get("ADMIN_PASSWORD")

    if not resolved_username:
        resolved_username = click.prompt("Administrator username", type=str)
    if not resolved_email:
        resolved_email = click.prompt("Administrator email", type=str)
    if not resolved_password:
        resolved_password = click.prompt(
            "Administrator password (min 8 chars)",
            hide_input=True,
            confirmation_prompt=True,
            type=str,
        )

    try:
        admin = create_admin_user(
            username=resolved_username,
            email=resolved_email,
            password=resolved_password,
            full_name=full_name,
        )
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    click.echo(f"Created administrator '{admin.username}' ({admin.email}) with role '{admin.role}'.")


@click.command("create-superadmin")
@click.option("--full-name", default=None, help="Super Admin full name (or set SUPERADMIN_FULL_NAME).")
@click.option("--username", default=None, help="Super Admin username (or set SUPERADMIN_USERNAME).")
@click.option("--email", default=None, help="Super Admin email (or set SUPERADMIN_EMAIL).")
@click.option("--password", default=None, help="Super Admin password (or set SUPERADMIN_PASSWORD).")
@with_appcontext
def create_superadmin_command(
    full_name: str | None,
    username: str | None,
    email: str | None,
    password: str | None,
) -> None:
    """Create the initial Super Admin account securely without hardcoded defaults."""
    resolved_full_name = full_name or os.environ.get("SUPERADMIN_FULL_NAME")
    resolved_username = username or os.environ.get("SUPERADMIN_USERNAME")
    resolved_email = email or os.environ.get("SUPERADMIN_EMAIL")
    resolved_password = password or os.environ.get("SUPERADMIN_PASSWORD")

    if not resolved_username:
        resolved_username = click.prompt("Super Admin username", type=str)
    if not resolved_email:
        resolved_email = click.prompt("Super Admin email", type=str)
    if not resolved_password:
        resolved_password = click.prompt(
            "Super Admin password (min 8 chars)",
            hide_input=True,
            confirmation_prompt=True,
            type=str,
        )

    try:
        superadmin = create_initial_superadmin(
            username=resolved_username,
            email=resolved_email,
            password=resolved_password,
            full_name=resolved_full_name,
        )
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    click.echo(
        f"Created Super Admin '{superadmin.username}' ({superadmin.email}) "
        f"with role '{superadmin.role}'."
    )


@click.command("promote-superadmin")
@click.option("--email", default=None, help="Email of an existing active administrator to promote.")
@with_appcontext
def promote_superadmin_command(email: str | None) -> None:
    """Safely promote an existing administrator account to Super Admin."""
    resolved_email = email or click.prompt("Existing administrator email", type=str)
    try:
        user = promote_admin_to_superadmin(resolved_email)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    click.echo(f"Promoted '{user.username}' ({user.email}) to role '{user.role}'.")


def register_cli_commands(flask_app: Flask) -> None:
    """Register custom Flask CLI commands on the application."""
    flask_app.cli.add_command(create_admin_command)
    flask_app.cli.add_command(create_superadmin_command)
    flask_app.cli.add_command(promote_superadmin_command)
