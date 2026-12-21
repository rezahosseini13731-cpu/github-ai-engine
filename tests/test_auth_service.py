from datetime import datetime, timezone
import pytest
from cryptography.fernet import Fernet
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db.models import Base, Project, ProjectMembership, User
from app.security.auth import (
    _totp_code, decode_access_token, generate_recovery_codes, hash_password,
    new_totp_secret, AuthenticationError,
)
from app.security.auth_service import authenticate
from app.security.crypto import encrypt_secret
from app.security.roles import Role


@pytest.fixture
def db_session(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("APP_ENCRYPTION_KEY", Fernet.generate_key().decode("ascii"))
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


def seed_owner(session: Session, *, totp_enabled: bool = True) -> tuple[User, str]:
    secret = new_totp_secret()
    user = User(
        id="owner-1",
        username="owner",
        password_hash=hash_password("a-long-owner-password"),
        is_active=True,
        totp_secret_ciphertext=encrypt_secret(secret) if totp_enabled else None,
        totp_enabled=totp_enabled,
    )
    project = Project(id="project-a", name="Demo", repository_full_name="org/demo")
    session.add_all([user, project])
    session.flush()
    session.add(ProjectMembership(user_id=user.id, project_id=project.id, role="owner"))
    session.commit()
    return user, secret


def test_login_requires_password_and_totp(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JWT_SECRET", "j" * 48)
    _, secret = seed_owner(db_session)
    code = _totp_code(secret, int(datetime.now(timezone.utc).timestamp() // 30))
    token = authenticate(
        db_session, username="owner", password="a-long-owner-password", totp_code=code
    )
    claims = decode_access_token(token)
    assert claims["project_roles"] == {"project-a": Role.OWNER.value}


def test_login_consumes_one_time_recovery_code(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JWT_SECRET", "j" * 48)
    user, _ = seed_owner(db_session)
    plain, hashes = generate_recovery_codes(2)
    user.recovery_code_hashes = hashes
    db_session.commit()

    token = authenticate(
        db_session, username="owner", password="a-long-owner-password",
        recovery_code=plain[0],
    )
    assert decode_access_token(token)["sub"] == "owner-1"
    refreshed = db_session.scalar(select(User).where(User.id == "owner-1"))
    assert len(refreshed.recovery_code_hashes) == 1
    with pytest.raises(AuthenticationError):
        authenticate(
            db_session, username="owner", password="a-long-owner-password",
            recovery_code=plain[0],
        )


def test_five_failed_logins_lock_account(db_session: Session) -> None:
    seed_owner(db_session)
    for _ in range(5):
        with pytest.raises(AuthenticationError):
            authenticate(
                db_session, username="owner", password="wrong-password",
                totp_code="000000",
            )
    user = db_session.scalar(select(User).where(User.id == "owner-1"))
    assert user.locked_until is not None
    with pytest.raises(AuthenticationError, match="locked"):
        authenticate(
            db_session, username="owner", password="a-long-owner-password",
            totp_code="000000",
        )


def test_login_fails_if_mfa_not_enrolled(db_session: Session) -> None:
    seed_owner(db_session, totp_enabled=False)
    with pytest.raises(AuthenticationError, match="MFA enrollment"):
        authenticate(
            db_session, username="owner", password="a-long-owner-password",
            totp_code="000000",
        )
