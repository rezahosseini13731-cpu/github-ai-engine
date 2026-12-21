from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Project, ProjectMembership, User
from app.security.auth import (
    AuthenticationError, consume_recovery_code, issue_access_token,
    verify_password, verify_totp,
)
from app.security.crypto import decrypt_secret


MAX_FAILED_LOGINS = 5
LOCKOUT_MINUTES = 15


def authenticate(
    session: Session, *, username: str, password: str,
    totp_code: str | None = None, recovery_code: str | None = None,
) -> str:
    """Verify credentials, apply lockout, and issue a short-lived scoped token."""
    if bool(totp_code) == bool(recovery_code):
        raise ValueError("Provide exactly one second-factor credential")

    token: str | None = None
    failure = False
    locked = False
    mfa_setup_required = False

    transaction = session.begin_nested() if session.in_transaction() else session.begin()
    with transaction:
        user = session.scalar(
            select(User).where(User.username == username).with_for_update()
        )
        now = datetime.now(timezone.utc)

        if user is None or not user.is_active:
            failure = True
        elif user.locked_until is not None and (
            user.locked_until.replace(tzinfo=timezone.utc)
            if user.locked_until.tzinfo is None else user.locked_until
        ) > now:
            locked = True
        elif not verify_password(password, user.password_hash):
            failure = True
        elif not user.totp_enabled or not user.totp_secret_ciphertext:
            mfa_setup_required = True
        else:
            second_factor_ok = False
            if totp_code:
                secret = decrypt_secret(user.totp_secret_ciphertext)
                second_factor_ok = verify_totp(secret, totp_code)
            elif recovery_code:
                second_factor_ok, remaining = consume_recovery_code(
                    recovery_code, user.recovery_code_hashes
                )
                if second_factor_ok:
                    user.recovery_code_hashes = remaining

            if not second_factor_ok:
                failure = True
            else:
                memberships = session.execute(
                    select(ProjectMembership.project_id, ProjectMembership.role)
                    .join(Project, Project.id == ProjectMembership.project_id)
                    .where(
                        ProjectMembership.user_id == user.id,
                        Project.enabled.is_(True),
                    )
                ).all()
                project_roles = {project_id: role for project_id, role in memberships}
                if not project_roles and not user.is_platform_owner:
                    failure = True
                else:
                    user.failed_login_attempts = 0
                    user.locked_until = None
                    token = issue_access_token(
                        user_id=user.id, project_roles=project_roles,
                        platform_owner=user.is_platform_owner,
                    )

        if failure and user is not None:
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= MAX_FAILED_LOGINS:
                user.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)

    if locked:
        raise AuthenticationError("Account temporarily locked")
    if mfa_setup_required:
        raise AuthenticationError("MFA enrollment is required before login")
    if failure or token is None:
        raise AuthenticationError("Invalid credentials or second factor")
    return token
