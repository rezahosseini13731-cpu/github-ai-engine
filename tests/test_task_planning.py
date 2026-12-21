from datetime import datetime, timezone
from decimal import Decimal

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.audit_store import AuditChainHead, verify_audit_chain
from app.db.models import Base, Project, ProjectMembership, Task, TaskPlan, User
from app.db.approval_store import decide_approval_record
from app.planning.contracts import TaskPlanProposal
from app.planning.service import (
    submit_task_plan,
    apply_task_plan_approval_decision,
    consume_approved_task_plan,
)
from app.tasks.states import TaskStatus


def proposal(**overrides):
    values = {
        "title": "Implement a safe feature",
        "objective": "Add a small feature with tests and security review.",
        "acceptance_criteria": ("All tests pass", "No permission bypass"),
        "steps": (
            {
                "step_id": "implementation",
                "title": "Implement feature",
                "assigned_role": "developer",
                "instructions": "Implement only the described feature.",
                "acceptance_criteria": ("Implementation is complete",),
                "depends_on": (),
                "max_tokens": 500,
                "max_cost_usd": "0.40",
            },
            {
                "step_id": "qa",
                "title": "Test feature",
                "assigned_role": "qa",
                "instructions": "Run the defined tests and report findings.",
                "acceptance_criteria": ("Tests are green",),
                "depends_on": ("implementation",),
                "max_tokens": 200,
                "max_cost_usd": "0.20",
            },
            {
                "step_id": "security",
                "title": "Review security",
                "assigned_role": "security",
                "instructions": "Review changes for security issues.",
                "acceptance_criteria": ("No critical findings",),
                "depends_on": ("implementation",),
                "max_tokens": 200,
                "max_cost_usd": "0.20",
            },
        ),
    }
    values.update(overrides)
    return TaskPlanProposal(**values)


def setup_db(*, status="queued", max_tokens=2000, max_cost="2.00"):
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(Project(
            id="project-1", name="Synthetic", repository_full_name="synthetic/example",
            enabled=True,
        ))
        session.add(Task(
            id="task-1", project_id="project-1", title="Synthetic task",
            description="No real repository", requested_by="owner-1", status=status,
            max_tokens=max_tokens, max_cost_usd=Decimal(max_cost),
            spent_tokens=0, spent_cost_usd=Decimal("0"),
        ))
        session.add(User(
            id="owner-1", username="owner", password_hash="not-used",
            is_active=True, is_platform_owner=True,
        ))
        session.flush()
        session.add(ProjectMembership(
            user_id="owner-1", project_id="project-1", role="owner",
        ))
        session.add(AuditChainHead(id=1, last_sequence=0, last_hash="0" * 64))
        session.commit()
    return engine


@pytest.mark.parametrize("bad_steps", [
    (
        {"step_id":"bad","title":"Bad","assigned_role":"owner","instructions":"x",
         "acceptance_criteria":["x"],"max_tokens":1,"max_cost_usd":"0.01"},
    ),
    (
        {"step_id":"a","title":"A","assigned_role":"developer","instructions":"x",
         "acceptance_criteria":["x"],"depends_on":["missing"],"max_tokens":1,"max_cost_usd":"0.01"},
    ),
    (
        {"step_id":"a","title":"A","assigned_role":"developer","instructions":"x",
         "acceptance_criteria":["x"],"depends_on":["b"],"max_tokens":1,"max_cost_usd":"0.01"},
        {"step_id":"b","title":"B","assigned_role":"qa","instructions":"x",
         "acceptance_criteria":["x"],"depends_on":["a"],"max_tokens":1,"max_cost_usd":"0.01"},
    ),
])
def test_plan_rejects_unauthorized_roles_unknown_dependencies_and_cycles(bad_steps):
    with pytest.raises(ValidationError):
        proposal(steps=bad_steps)


def test_valid_plan_is_persisted_and_owner_approval_is_requested():
    engine = setup_db()
    with Session(engine) as session:
        plan, approval = submit_task_plan(
            session, task_id="task-1", requested_by="agent:project_manager",
            proposal=proposal(),
            planner_provider="cloudflare",
            planner_model="@cf/zai-org/glm-4.7-flash",
            planner_input_tokens=100,
            planner_output_tokens=80,
            planner_cost_usd=Decimal("0.000100"),
        )
        session.commit()
        assert plan.revision == 1
        assert plan.status == "pending_approval"
        assert plan.planner_provider == "cloudflare"
        assert plan.planner_model == "@cf/zai-org/glm-4.7-flash"
        assert plan.planner_input_tokens == 100
        assert plan.planner_output_tokens == 80
        assert plan.planner_cost_usd == Decimal("0.000100")
        assert len(plan.plan_sha256) == 64
        assert approval.action == "task.execute"
        assert approval.status == "pending"
        assert approval.payload_sha256
        with pytest.raises(PermissionError):
            consume_approved_task_plan(session, approval_id=approval.id)
        assert session.get(Task, "task-1").status == TaskStatus.AWAITING_APPROVAL.value
        assert verify_audit_chain(session)


def test_owner_approval_marks_plan_approved_and_rejection_allows_revision():
    engine = setup_db()
    with Session(engine) as session:
        first, first_approval = submit_task_plan(
            session, task_id="task-1", requested_by="agent:project_manager",
            proposal=proposal(),
        )
        session.commit()
        approved_record = decide_approval_record(
            session, approval_id=first_approval.id, approver_id="owner-1",
            decision="approved",
        )
        apply_task_plan_approval_decision(session, approval=approved_record)
        session.commit()
        assert session.get(TaskPlan, first.id).status == "approved"
        accepted = consume_approved_task_plan(session, approval_id=first_approval.id)
        session.commit()
        assert accepted.status == "accepted_for_execution"
        assert session.get(Task, "task-1").status == TaskStatus.APPROVED.value

    engine = setup_db()
    with Session(engine) as session:
        first, first_approval = submit_task_plan(
            session, task_id="task-1", requested_by="agent:project_manager",
            proposal=proposal(),
        )
        session.commit()
        rejected_record = decide_approval_record(
            session, approval_id=first_approval.id, approver_id="owner-1",
            decision="rejected",
        )
        apply_task_plan_approval_decision(session, approval=rejected_record)
        session.commit()
        assert session.get(TaskPlan, first.id).status == "rejected"
        assert session.get(Task, "task-1").status == TaskStatus.PLANNING.value
        second, _ = submit_task_plan(
            session, task_id="task-1", requested_by="agent:project_manager",
            proposal=proposal(title="Revised plan"),
        )
        session.commit()
        assert second.revision == 2


def test_plan_budget_must_fit_task_budget():
    engine = setup_db(max_tokens=800, max_cost="0.70")
    with Session(engine) as session:
        with pytest.raises(PermissionError):
            submit_task_plan(
                session, task_id="task-1", requested_by="agent:project_manager",
                proposal=proposal(),
            )
        assert session.query(TaskPlan).count() == 0
        assert session.get(Task, "task-1").status == TaskStatus.QUEUED.value


def test_plan_requires_enabled_project_and_planning_state():
    engine = setup_db(status=TaskStatus.RUNNING.value)
    with Session(engine) as session:
        with pytest.raises(PermissionError):
            submit_task_plan(
                session, task_id="task-1", requested_by="agent:project_manager",
                proposal=proposal(),
            )
    engine2 = setup_db()
    with Session(engine2) as session:
        session.get(Project, "project-1").enabled = False
        session.commit()
        with pytest.raises(LookupError):
            submit_task_plan(
                session, task_id="task-1", requested_by="agent:project_manager",
                proposal=proposal(),
            )


def test_plan_requires_explicit_token_and_cost_budgets():
    engine = setup_db(max_tokens=None)
    with Session(engine) as session:
        with pytest.raises(PermissionError, match="Explicit task token and cost budgets"):
            submit_task_plan(
                session, task_id="task-1", requested_by="agent:project_manager",
                proposal=proposal(),
            )
        assert session.query(TaskPlan).count() == 0
