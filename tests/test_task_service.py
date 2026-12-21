from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db.approval_store import consume_approval_record, create_approval_record, decide_approval_record
from app.db.audit_store import AuditChainHead
from app.db.models import Base, Project, ProjectMembership, Task, User
from app.security.auth import hash_password
from app.tasks.service import create_task, record_usage, transition_task
from app.tasks.states import TaskStatus


def setup_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add_all([
            Project(id="p1", name="Demo", repository_full_name="org/demo"),
            User(id="owner-1", username="owner", password_hash=hash_password("long-owner-password")),
        ])
        session.flush()
        session.add(ProjectMembership(user_id="owner-1", project_id="p1", role="owner"))
        session.add(AuditChainHead(id=1, last_sequence=0, last_hash="0" * 64))
        session.commit()
    return engine


def test_task_requires_consumed_owner_approval_before_execution() -> None:
    engine = setup_db()
    with Session(engine) as session:
        task = create_task(
            session, project_id="p1", title="Implement feature",
            description="Synthetic test task", requested_by="agent-dev",
        )
        session.commit()
        transition_task(
            session, task_id=task.id, actor_id="orchestrator",
            target=TaskStatus.PLANNING, system=True,
        )
        transition_task(
            session, task_id=task.id, actor_id="orchestrator",
            target=TaskStatus.AWAITING_APPROVAL, system=True,
        )
        with pytest.raises(PermissionError):
            transition_task(
                session, task_id=task.id, actor_id="orchestrator",
                target=TaskStatus.APPROVED, system=True,
            )
        approval = create_approval_record(
            session, project_id="p1", requested_by="agent-dev",
            action="task.execute", payload={"task_id": task.id, "plan_sha256": "a" * 64},
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        )
        decide_approval_record(
            session, approval_id=approval.id, approver_id="owner-1", decision="approved"
        )
        consume_approval_record(
            session, approval_id=approval.id, actor_id="agent-dev",
            project_id="p1", action="task.execute",
            payload={"task_id": task.id, "plan_sha256": "a" * 64},
        )
        approved = transition_task(
            session, task_id=task.id, actor_id="orchestrator",
            target=TaskStatus.APPROVED, system=True, approval_id=approval.id,
        )
        assert approved.status == TaskStatus.APPROVED.value
        running = transition_task(
            session, task_id=task.id, actor_id="orchestrator",
            target=TaskStatus.RUNNING, system=True,
        )
        assert running.status == TaskStatus.RUNNING.value


def test_task_rejects_invalid_state_transition() -> None:
    engine = setup_db()
    with Session(engine) as session:
        task = create_task(
            session, project_id="p1", title="Task", description="",
            requested_by="owner-1",
        )
        session.commit()
        with pytest.raises(ValueError, match="Invalid task transition"):
            transition_task(
                session, task_id=task.id, actor_id="orchestrator",
                target=TaskStatus.COMPLETED, system=True,
            )


def test_task_budget_overrun_fails_closed() -> None:
    engine = setup_db()
    with Session(engine) as session:
        task = create_task(
            session, project_id="p1", title="Budgeted task", description="",
            requested_by="owner-1", max_tokens=100,
            max_cost_usd=Decimal("0.50"),
        )
        session.commit()
        task.status = TaskStatus.RUNNING.value
        session.commit()
        updated = record_usage(
            session, task_id=task.id, actor_id="agent-dev",
            input_tokens=80, output_tokens=30, cost_usd=Decimal("0.10"),
        )
        assert updated.status == TaskStatus.FAILED.value
        assert updated.failure_reason == "budget_exceeded"
        assert updated.spent_tokens == 110


def test_task_cannot_transition_after_terminal_state() -> None:
    engine = setup_db()
    with Session(engine) as session:
        task = create_task(
            session, project_id="p1", title="Cancel me", description="",
            requested_by="owner-1",
        )
        session.commit()
        transition_task(
            session, task_id=task.id, actor_id="owner-1",
            target=TaskStatus.CANCELLED,
        )
        with pytest.raises(ValueError):
            transition_task(
                session, task_id=task.id, actor_id="orchestrator",
                target=TaskStatus.PLANNING, system=True,
            )


def test_planning_model_usage_is_counted_before_execution():
    engine = setup_db()
    with Session(engine) as session:
        task = create_task(
            session, project_id="p1", title="Planning usage", description="",
            requested_by="owner-1", max_tokens=100, max_cost_usd=Decimal("0.50"),
        )
        session.commit()
        transition_task(
            session, task_id=task.id, actor_id="agent:project_manager",
            target=TaskStatus.PLANNING, system=True,
        )
        updated = record_usage(
            session, task_id=task.id, actor_id="agent:project_manager",
            input_tokens=20, output_tokens=10, cost_usd=Decimal("0.01"),
        )
        assert updated.status == TaskStatus.PLANNING.value
        assert updated.spent_tokens == 30
        assert Decimal(str(updated.spent_cost_usd)) == Decimal("0.010000")


def test_planning_model_usage_budget_overrun_fails_closed():
    engine = setup_db()
    with Session(engine) as session:
        task = create_task(
            session, project_id="p1", title="Planning budget", description="",
            requested_by="owner-1", max_tokens=20, max_cost_usd=Decimal("0.50"),
        )
        session.commit()
        transition_task(
            session, task_id=task.id, actor_id="agent:project_manager",
            target=TaskStatus.PLANNING, system=True,
        )
        updated = record_usage(
            session, task_id=task.id, actor_id="agent:project_manager",
            input_tokens=15, output_tokens=10, cost_usd=Decimal("0.01"),
        )
        assert updated.status == TaskStatus.FAILED.value
        assert updated.failure_reason == "budget_exceeded"


def test_usage_is_recorded_if_task_is_cancelled_during_inflight_planning():
    engine = setup_db()
    with Session(engine) as session:
        task = create_task(
            session, project_id="p1", title="Cancelled planning", description="",
            requested_by="owner-1", max_tokens=100, max_cost_usd=Decimal("0.50"),
        )
        session.commit()
        transition_task(
            session, task_id=task.id, actor_id="agent:project_manager",
            target=TaskStatus.PLANNING, system=True,
        )
        transition_task(
            session, task_id=task.id, actor_id="owner-1",
            target=TaskStatus.CANCELLED, reason="owner_cancelled",
        )
        updated = record_usage(
            session, task_id=task.id, actor_id="agent:project_manager",
            input_tokens=20, output_tokens=10, cost_usd=Decimal("0.01"),
        )
        assert updated.status == TaskStatus.CANCELLED.value
        assert updated.spent_tokens == 30
        assert Decimal(str(updated.spent_cost_usd)) == Decimal("0.010000")
