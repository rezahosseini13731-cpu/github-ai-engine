import pytest
from cryptography.fernet import Fernet
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.bootstrap import bootstrap_initial_owner
from app.db.models import Base, User
from app.security.auth import verify_password
from app.security.crypto import decrypt_secret


def test_bootstrap_creates_one_platform_owner(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENCRYPTION_KEY", Fernet.generate_key().decode("ascii"))
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        with session.begin():
            result = bootstrap_initial_owner(
                session, username="Owner", password="a-long-bootstrap-password"
            )
        owner = session.scalar(select(User).where(User.id == result.user_id))
        assert owner.username == "owner"
        assert owner.is_platform_owner is True
        assert owner.totp_enabled is True
        assert verify_password("a-long-bootstrap-password", owner.password_hash)
        assert decrypt_secret(owner.totp_secret_ciphertext) == result.totp_secret
        assert len(owner.recovery_code_hashes) == 10


def test_bootstrap_refuses_second_run(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENCRYPTION_KEY", Fernet.generate_key().decode("ascii"))
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        with session.begin():
            bootstrap_initial_owner(
                session, username="owner", password="a-long-bootstrap-password"
            )
        with pytest.raises(RuntimeError, match="user table is empty"):
            with session.begin():
                bootstrap_initial_owner(
                    session, username="second", password="another-long-password"
                )
