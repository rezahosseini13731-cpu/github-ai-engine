from datetime import datetime, timezone

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_db
from app.db.models import AuditChainHead, Base, Project, ProjectMembership, User
from app.main import app
from app.security.auth import _totp_code, hash_password, issue_access_token, new_totp_secret
from app.security.crypto import encrypt_secret


@pytest.fixture
def project_client(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "z" * 48)
    monkeypatch.setenv("APP_ENCRYPTION_KEY", Fernet.generate_key().decode("ascii"))
    monkeypatch.setenv("GITHUB_ALLOWED_REPOSITORIES", "org/demo,org/second")
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    secret = new_totp_secret()
    with factory() as session:
        session.add_all([
            User(id="platform-owner", username="owner", password_hash=hash_password("a-long-owner-password"), is_active=True, is_platform_owner=True, totp_secret_ciphertext=encrypt_secret(secret), totp_enabled=True),
            User(id="project-user", username="member", password_hash=hash_password("a-long-member-password"), is_active=True),
            Project(id="p-existing", name="Existing", repository_full_name="org/second"),
        ])
        session.flush()
        session.add(ProjectMembership(user_id="project-user", project_id="p-existing", role="developer"))
        session.add(AuditChainHead(id=1, last_sequence=0, last_hash="0" * 64))
        session.commit()

    def override_get_db():
        with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        code = _totp_code(secret, int(datetime.now(timezone.utc).timestamp() // 30))
        login = client.post("/auth/login", json={"username": "owner", "password": "a-long-owner-password", "totp_code": code})
        yield client, login.json()["access_token"], issue_access_token(user_id="project-user", project_roles={"p-existing": "developer"})
    app.dependency_overrides.clear()
    engine.dispose()


def test_platform_owner_can_register_allowlisted_project(project_client):
    client, token, _ = project_client
    response = client.post("/projects", headers={"Authorization": f"Bearer {token}"}, json={
        "project_id": "demo-project", "name": "Demo", "repository_full_name": "Org/Demo",
    })
    assert response.status_code == 201
    assert response.json()["repository_full_name"] == "org/demo"


def test_project_user_cannot_register_project(project_client):
    client, _, token = project_client
    response = client.post("/projects", headers={"Authorization": f"Bearer {token}"}, json={
        "project_id": "new-project", "name": "New Project", "repository_full_name": "org/demo",
    })
    assert response.status_code == 403


def test_platform_owner_cannot_register_repository_outside_allowlist(project_client):
    client, token, _ = project_client
    response = client.post("/projects", headers={"Authorization": f"Bearer {token}"}, json={
        "project_id": "outside-project", "name": "Outside", "repository_full_name": "org/not-allowed",
    })
    assert response.status_code == 403


def test_project_user_lists_only_membership_projects(project_client):
    client, _, token = project_client
    response = client.get("/projects", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == ["p-existing"]
