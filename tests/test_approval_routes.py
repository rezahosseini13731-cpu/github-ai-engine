from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_db
from app.db.approval_store import create_approval_record
from app.db.models import AuditChainHead, Base, Project, ProjectMembership, User
from app.main import app
from app.security.auth import hash_password, issue_access_token


@pytest.fixture
def approval_client(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "a" * 48)
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session:
        session.add_all([
            Project(id="p1", name="Demo", repository_full_name="org/demo"),
            User(id="owner-1", username="owner", password_hash=hash_password("long-owner-password")),
            User(id="dev-1", username="developer", password_hash=hash_password("long-developer-password")),
        ])
        session.flush()
        session.add_all([
            ProjectMembership(user_id="owner-1", project_id="p1", role="owner"),
            ProjectMembership(user_id="dev-1", project_id="p1", role="developer"),
            AuditChainHead(id=1, last_sequence=0, last_hash="0" * 64),
        ])
        session.commit()
        approval = create_approval_record(
            session, project_id="p1", requested_by="agent-dev",
            action="create_pull_request", payload={"branch": "task-1"},
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        )
        session.commit()

    def override_get_db():
        with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        owner_token = issue_access_token(user_id="owner-1", project_roles={"p1": "owner"})
        dev_token = issue_access_token(user_id="dev-1", project_roles={"p1": "developer"})
        yield client, approval.id, owner_token, dev_token
    app.dependency_overrides.clear()
    engine.dispose()


def test_project_owner_can_review_and_approve(approval_client):
    client, approval_id, owner_token, _ = approval_client
    headers = {"Authorization": f"Bearer {owner_token}"}
    inbox = client.get("/projects/p1/approvals", headers=headers)
    assert inbox.status_code == 200 and inbox.json()[0]["id"] == approval_id
    decision = client.post(
        f"/approvals/{approval_id}/decision", headers=headers,
        json={"decision": "approved"},
    )
    assert decision.status_code == 200
    assert decision.json()["status"] == "approved"
    assert decision.json()["payload"] == {"branch": "task-1"}


def test_developer_cannot_approve_project_action(approval_client):
    client, approval_id, _, dev_token = approval_client
    response = client.post(
        f"/approvals/{approval_id}/decision",
        headers={"Authorization": f"Bearer {dev_token}"},
        json={"decision": "approved"},
    )
    assert response.status_code == 403
