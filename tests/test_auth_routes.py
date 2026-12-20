from datetime import datetime, timezone
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_db
from app.db.models import Base, User
from app.main import app
from app.security.auth import _totp_code, hash_password, new_totp_secret
from app.security.crypto import encrypt_secret


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("JWT_SECRET", "z" * 48)
    monkeypatch.setenv("APP_ENCRYPTION_KEY", Fernet.generate_key().decode("ascii"))
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    secret = new_totp_secret()
    with factory() as session:
        session.add(User(
            id="owner-1",
            username="owner",
            password_hash=hash_password("a-long-owner-password"),
            is_active=True,
            is_platform_owner=True,
            totp_secret_ciphertext=encrypt_secret(secret),
            totp_enabled=True,
        ))
        session.commit()

    def override_get_db():
        with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client, secret
    app.dependency_overrides.clear()
    engine.dispose()


def test_login_me_and_logout_revokes_token(client) -> None:
    test_client, secret = client
    code = _totp_code(secret, int(datetime.now(timezone.utc).timestamp() // 30))
    response = test_client.post("/auth/login", json={
        "username": "owner",
        "password": "a-long-owner-password",
        "totp_code": code,
    })
    assert response.status_code == 200
    token = response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    me = test_client.get("/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["platform_owner"] is True

    logout = test_client.post("/auth/logout", headers=headers)
    assert logout.status_code == 200
    assert logout.json()["revoked"] is True
    assert test_client.get("/auth/me", headers=headers).status_code == 401


def test_protected_route_rejects_missing_token(client) -> None:
    test_client, _ = client
    assert test_client.get("/auth/me").status_code == 401
