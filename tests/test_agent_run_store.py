from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.agents.contracts import AgentHandoff, AgentOutput
from app.agents.run_store import finish_agent_run, start_agent_run
from app.db.audit_store import verify_audit_chain
from app.db.models import AgentRun, AuditChainHead, Base, Project, Task
from app.security.roles import Role
from app.tasks.states import TaskStatus


def make_db(*, task_status: str = "running", max_tokens: int = 1000):
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(Project(
            id="project-1",
            name="Synthetic",
            repository_full_name="synthetic/example",
            default_branch="main",
            enabled=True,
        ))
        session.add(Task(
            id="task-1",
            project_id="project-1",
            title="Synthetic task",
            description="No real repository",
            requested_by="owner-1",
            status=task_status,
            max_tokens=max_tokens,
            max_cost_usd=Decimal("1.00"),
            spent_tokens=0,
            spent_cost_usd=Decimal("0"),
        ))
        session.add(AuditChainHead(id=1, last_sequence=0, last_hash="0" * 64))
        session.commit()
    return engine


def make_handoff(**overrides):
    values = {
        "task_id": "task-1",
        "project_id": "project-1",
        "from_role": Role.PROJECT_MANAGER,
        "to_role": Role.DEVELOPER,
        "step_id": "step-1",
        "instructions": "Implement the synthetic approved task.",
        "acceptance_criteria": ("Tests pass",),
        "context_sha256": "a" * 64,
        "max_tokens": 100,
        "max_cost_usd": Decimal("0.50"),
    }
    values.update(overrides)
    return AgentHandoff(**values)


def make_output(**overrides):
    values = {
        "task_id": "task-1",
        "project_id": "project-1",
        "step_id": "step-1",
        "context_sha256": "a" * 64,
        "role": Role.DEVELOPER,
        "status": "succeeded",
        "summary": "Synthetic implementation completed.",
        "input_tokens": 20,
        "output_tokens": 30,
        "cost_usd": Decimal("0.10"),
    }
    values.update(overrides)
    return AgentOutput(**values)


def start_developer_run(session, handoff=None):
    return start_agent_run(
        session,
        task_id="task-1",
        agent_role=Role.DEVELOPER,
        expected_from_role=Role.PROJECT_MANAGER,
        handoff=handoff or make_handoff(),
        provider="cloudflare",
        model="@cf/zai-org/glm-4.7-flash",
    )


def test_agent_run_requires_running_owner_approved_task():
    engine = make_db(task_status=TaskStatus.APPROVED.value)
    with Session(engine) as session:
        with pytest.raises(PermissionError):
            start_developer_run(session)


def test_only_specialist_roles_can_start_runs():
    engine = make_db()
    with Session(engine) as session:
        with pytest.raises(PermissionError):
            start_agent_run(
                session,
                task_id="task-1",
                agent_role=Role.OWNER,
                expected_from_role=Role.PROJECT_MANAGER,
                handoff=make_handoff(),
                provider="cloudflare",
                model="@cf/zai-org/glm-4.7-flash",
            )


def test_only_one_active_run_per_task():
    engine = make_db()
    with Session(engine) as session:
        start_developer_run(session)
        with pytest.raises(PermissionError):
            start_agent_run(
                session,
                task_id="task-1",
                agent_role=Role.QA,
                expected_from_role=Role.DEVELOPER,
                handoff=make_handoff(from_role=Role.DEVELOPER, to_role=Role.QA),
                provider="cloudflare",
                model="@cf/zai-org/glm-4.7-flash",
            )


def test_disabled_project_cannot_start_agent_run():
    engine = make_db()
    with Session(engine) as session:
        session.get(Project, "project-1").enabled = False
        session.commit()
        with pytest.raises(PermissionError):
            start_developer_run(session)


def test_start_rejects_handoff_exceeding_remaining_task_budget():
    engine = make_db(max_tokens=40)
    with Session(engine) as session:
        with pytest.raises(PermissionError):
            start_developer_run(session)


def test_run_completion_persists_result_usage_and_audit():
    engine = make_db()
    with Session(engine) as session:
        run = start_developer_run(session)
        completed = finish_agent_run(
            session, run_id=run.id, handoff=make_handoff(), output=make_output(),
        )
        session.commit()
        assert completed.status == "succeeded"
        assert completed.input_tokens == 20
        assert completed.output_tokens == 30
        assert Decimal(str(completed.cost_usd)) == Decimal("0.100000")
        task = session.get(Task, "task-1")
        assert task.spent_tokens == 50
        assert task.status == TaskStatus.RUNNING.value
        assert verify_audit_chain(session) is True


def test_run_rejects_output_from_wrong_task_or_role_and_changed_handoff():
    engine = make_db()
    with Session(engine) as session:
        run = start_developer_run(session)
        with pytest.raises(PermissionError):
            finish_agent_run(
                session, run_id=run.id,
                handoff=make_handoff(task_id="task-other"),
                output=make_output(task_id="task-other"),
            )
        with pytest.raises(PermissionError):
            finish_agent_run(
                session, run_id=run.id,
                handoff=make_handoff(),
                output=make_output(role=Role.QA),
            )
        with pytest.raises(PermissionError):
            finish_agent_run(
                session, run_id=run.id,
                handoff=make_handoff(instructions="changed after run start"),
                output=make_output(),
            )
        assert session.get(AgentRun, run.id).status == "running"


def test_run_budget_overrun_fails_task_and_agent_run_closed():
    engine = make_db()
    with Session(engine) as session:
        handoff = make_handoff(max_tokens=40)
        run = start_developer_run(session, handoff=handoff)
        completed = finish_agent_run(
            session,
            run_id=run.id,
            handoff=handoff,
            output=make_output(input_tokens=25, output_tokens=20),
        )
        assert completed.status == "failed"
        task = session.get(Task, "task-1")
        assert task.status == TaskStatus.FAILED.value
        assert task.failure_reason == "agent_run_budget_exceeded"
        assert task.spent_tokens == 45


def test_completed_run_cannot_be_completed_again():
    engine = make_db()
    with Session(engine) as session:
        run = start_developer_run(session)
        finish_agent_run(
            session, run_id=run.id, handoff=make_handoff(), output=make_output(),
        )
        with pytest.raises(ValueError):
            finish_agent_run(
                session, run_id=run.id, handoff=make_handoff(), output=make_output(),
            )


def test_inflight_agent_usage_is_recorded_after_task_cancellation():
    engine = make_db()
    with Session(engine) as session:
        run = start_developer_run(session)
        task = session.get(Task, "task-1")
        task.status = TaskStatus.CANCELLED.value
        session.commit()
        completed = finish_agent_run(
            session, run_id=run.id, handoff=make_handoff(), output=make_output(),
        )
        session.commit()
        assert completed.status == "cancelled"
        task = session.get(Task, "task-1")
        assert task.status == TaskStatus.CANCELLED.value
        assert task.spent_tokens == 50
        assert verify_audit_chain(session) is True
