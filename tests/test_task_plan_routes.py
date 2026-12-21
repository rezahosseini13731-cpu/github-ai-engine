import json
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_db
from app.db.models import AuditChainHead, Base, Project, ProjectMembership, Task, TaskPlan, User
from app.main import app
from app.providers.base import ModelReply
from app.security.auth import issue_access_token


class FakePlanner:
    async def generate(self, *, system: str, prompt: str) -> ModelReply:
        plan = {
            "title": "Safe synthetic change",
            "objective": "Implement a tiny isolated test change.",
            "acceptance_criteria": ["All tests pass"],
            "steps": [
                {
                    "step_id": "implementation",
                    "title": "Implement",
                    "assigned_role": "developer",
                    "instructions": "Implement the synthetic change only.",
                    "acceptance_criteria": ["Change is complete"],
                    "depends_on": [],
                    "max_tokens": 500,
                    "max_cost_usd": "0.40",
                },
                {
                    "step_id": "qa",
                    "title": "Test",
                    "assigned_role": "qa",
                    "instructions": "Run the synthetic tests.",
                    "acceptance_criteria": ["Tests pass"],
                    "depends_on": ["implementation"],
                    "max_tokens": 200,
                    "max_cost_usd": "0.20",
                },
                {
                    "step_id": "security",
                    "title": "Review",
                    "assigned_role": "security",
                    "instructions": "Review the synthetic change.",
                    "acceptance_criteria": ["No critical finding"],
                    "depends_on": ["implementation"],
                    "max_tokens": 200,
                    "max_cost_usd": "0.20",
                },
            ],
        }
        return ModelReply(
            text=json.dumps(plan),
            provider="cloudflare",
            model="@cf/zai-org/glm-4.7-flash",
            input_tokens=50,
            output_tokens=20,
            cost_usd=Decimal("0.000100"),
        )


@pytest.fixture
def planner_client(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "p" * 48)
    monkeypatch.setattr("app.api.routes.plans.CloudflareWorkersAIProvider", FakePlanner)
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session:
        session.add(Project(
            id="p1", name="Synthetic", repository_full_name="synthetic/example",
        ))
        session.add(User(
            id="pm-1", username="pm", password_hash="not-used", is_active=True,
        ))
        session.flush()
        session.add(ProjectMembership(
            user_id="pm-1", project_id="p1", role="project_manager",
        ))
        session.add(AuditChainHead(id=1, last_sequence=0, last_hash="0" * 64))
        session.commit()

    def override_get_db():
        with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    token = issue_access_token(
        user_id="pm-1", project_roles={"p1": "project_manager"},
    )
    with TestClient(app) as client:
        yield client, token, factory
    app.dependency_overrides.clear()
    engine.dispose()


def test_model_generated_plan_records_usage_and_waits_for_owner(planner_client):
    client, token, factory = planner_client
    headers = {"Authorization": f"Bearer {token}"}
    created = client.post(
        "/projects/p1/tasks",
        headers=headers,
        json={
            "title": "Synthetic feature",
            "description": "A harmless isolated test task.",
            "max_tokens": 2000,
            "max_cost_usd": "2.00",
        },
    )
    assert created.status_code == 201
    task_id = created.json()["id"]

    generated = client.post(f"/tasks/{task_id}/plan/generate", headers=headers)
    assert generated.status_code == 201, generated.text
    body = generated.json()
    assert body["status"] == "pending_approval"
    assert body["planner_provider"] == "cloudflare"
    assert body["planner_model"] == "@cf/zai-org/glm-4.7-flash"
    assert body["planner_input_tokens"] == 50
    assert body["planner_output_tokens"] == 20
    assert body["approval_id"]

    with factory() as session:
        task = session.get(Task, task_id)
        plan = session.get(TaskPlan, body["id"])
        assert task.status == "awaiting_approval"
        assert task.spent_tokens == 70
        assert Decimal(str(task.spent_cost_usd)) == Decimal("0.000100")
        assert plan.plan_sha256 == body["plan_sha256"]
