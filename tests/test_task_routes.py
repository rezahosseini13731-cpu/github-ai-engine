import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_db
from app.db.models import AuditChainHead, Base, Project, ProjectMembership, User
from app.main import app
from app.security.auth import hash_password, issue_access_token


@pytest.fixture
def task_client(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "t" * 48)
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session:
        session.add_all([
            Project(id="p1", name="Demo", repository_full_name="org/demo"),
            User(id="pm-1", username="pm", password_hash=hash_password("a-long-project-manager-password")),
            User(id="dev-1", username="dev", password_hash=hash_password("a-long-developer-password")),
        ])
        session.flush()
        session.add_all([
            ProjectMembership(user_id="pm-1", project_id="p1", role="project_manager"),
            ProjectMembership(user_id="dev-1", project_id="p1", role="developer"),
            AuditChainHead(id=1, last_sequence=0, last_hash="0" * 64),
        ])
        session.commit()

    def override_get_db():
        with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        pm_token = issue_access_token(user_id="pm-1", project_roles={"p1": "project_manager"})
        dev_token = issue_access_token(user_id="dev-1", project_roles={"p1": "developer"})
        yield client, pm_token, dev_token
    app.dependency_overrides.clear()
    engine.dispose()


def test_project_manager_can_create_list_and_cancel_task(task_client):
    client, pm_token, _ = task_client
    headers = {"Authorization": f"Bearer {pm_token}"}
    created = client.post("/projects/p1/tasks", headers=headers, json={
        "title": "Build test coverage", "description": "Synthetic test", "priority": 2,
        "max_tokens": 5000, "max_cost_usd": "1.25",
    })
    assert created.status_code == 201
    task = created.json()
    assert task["status"] == "queued"
    listed = client.get("/projects/p1/tasks", headers=headers)
    assert listed.status_code == 200 and len(listed.json()) == 1
    cancelled = client.post(f"/tasks/{task['id']}/cancel", headers=headers, json={"reason": "owner requested"})
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"


def test_developer_cannot_create_task(task_client):
    client, _, dev_token = task_client
    response = client.post("/projects/p1/tasks", headers={"Authorization": f"Bearer {dev_token}"}, json={
        "title": "Unauthorized task",
    })
    assert response.status_code == 403
