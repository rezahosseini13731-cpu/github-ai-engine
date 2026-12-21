"""Persist validated task plans and request Owner approval; never execute work."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.approval_store import create_approval_record, consume_approval_record
from app.db.audit_store import append_audit_event
from app.db.models import ApprovalRecord, Project, Task, TaskPlan
from app.planning.contracts import TaskPlanProposal
from app.tasks.service import transition_task
from app.tasks.states import TaskStatus


def _transaction(session: Session):
    return session.begin_nested() if session.in_transaction() else session.begin()


def _canonical_plan(proposal: TaskPlanProposal) -> tuple[str, str]:
    payload = proposal.model_dump(mode="json")
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return encoded, hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def submit_task_plan(
    session: Session,
    *,
    task_id: str,
    requested_by: str,
    proposal: TaskPlanProposal,
    planner_provider: str | None = None,
    planner_model: str | None = None,
    planner_input_tokens: int | None = None,
    planner_output_tokens: int | None = None,
    planner_cost_usd: Decimal | None = None,
) -> tuple[TaskPlan, object]:
    """Validate and persist a plan, then create a payload-bound Owner approval."""
    if not requested_by.strip():
        raise ValueError("Plan requester is required")

    with _transaction(session):
        task = session.scalar(select(Task).where(Task.id == task_id).with_for_update())
        if task is None:
            raise LookupError("Task not found")
        project = session.get(Project, task.project_id)
        if project is None or not project.enabled:
            raise LookupError("Project not found or disabled")
        if task.status not in {TaskStatus.QUEUED.value, TaskStatus.PLANNING.value}:
            raise PermissionError("A plan can only be submitted for a queued or planning task")
        if task.max_tokens is None or task.max_cost_usd is None:
            raise PermissionError("Explicit task token and cost budgets are required before planning")

        remaining_tokens = None if task.max_tokens is None else task.max_tokens - task.spent_tokens
        remaining_cost = (
            None if task.max_cost_usd is None
            else Decimal(str(task.max_cost_usd)) - Decimal(str(task.spent_cost_usd or 0))
        )
        plan_tokens = sum(step.max_tokens for step in proposal.steps)
        plan_cost = sum((step.max_cost_usd for step in proposal.steps), Decimal("0"))
        if remaining_tokens is not None and plan_tokens > remaining_tokens:
            raise PermissionError("Plan exceeds the task's remaining token budget")
        if remaining_cost is not None and plan_cost > remaining_cost:
            raise PermissionError("Plan exceeds the task's remaining cost budget")

        if task.status == TaskStatus.QUEUED.value:
            transition_task(
                session, task_id=task.id, actor_id="agent:project_manager",
                target=TaskStatus.PLANNING, system=True,
            )

        revision = session.scalar(
            select(func.coalesce(func.max(TaskPlan.revision), 0)).where(TaskPlan.task_id == task.id)
        ) + 1
        plan_json, plan_sha256 = _canonical_plan(proposal)
        approval_payload = {
            "task_id": task.id,
            "plan_revision": revision,
            "plan_sha256": plan_sha256,
        }
        approval = create_approval_record(
            session,
            project_id=task.project_id,
            requested_by=requested_by,
            action="task.execute",
            payload=approval_payload,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
        )
        plan = TaskPlan(
            task_id=task.id,
            revision=revision,
            plan_json=plan_json,
            plan_sha256=plan_sha256,
            status="pending_approval",
            approval_id=approval.id,
            created_by=requested_by,
            planner_provider=planner_provider,
            planner_model=planner_model,
            planner_input_tokens=planner_input_tokens,
            planner_output_tokens=planner_output_tokens,
            planner_cost_usd=planner_cost_usd,
        )
        session.add(plan)
        session.flush()
        transition_task(
            session, task_id=task.id, actor_id="agent:project_manager",
            target=TaskStatus.AWAITING_APPROVAL, system=True,
        )
        append_audit_event(
            session,
            actor_id="agent:project_manager",
            project_id=task.project_id,
            action="task.plan.submitted",
            outcome="pending_approval",
            details={
                "task_id": task.id,
                "plan_id": plan.id,
                "plan_revision": revision,
                "plan_sha256": plan_sha256,
                "approval_id": approval.id,
                "step_count": len(proposal.steps),
                "budget_tokens": plan_tokens,
                "budget_cost_usd": str(plan_cost),
            },
        )
        session.flush()
        return plan, approval


def apply_task_plan_approval_decision(
    session: Session,
    *,
    approval: ApprovalRecord,
) -> TaskPlan | None:
    """Apply an Owner's decision to its exact plan; rejected plans return to planning."""
    with _transaction(session):
        plan = session.scalar(
            select(TaskPlan).where(TaskPlan.approval_id == approval.id).with_for_update()
        )
        if plan is None:
            return None
        if plan.status != "pending_approval":
            raise ValueError("Task plan approval has already been resolved")
        try:
            payload = json.loads(approval.payload_json)
        except (TypeError, ValueError) as exc:
            raise ValueError("Task plan approval payload is invalid") from exc
        if (
            payload.get("task_id") != plan.task_id
            or payload.get("plan_revision") != plan.revision
            or payload.get("plan_sha256") != plan.plan_sha256
        ):
            raise PermissionError("Approval payload does not match the persisted task plan")

        task = session.scalar(
            select(Task).where(Task.id == plan.task_id).with_for_update()
        )
        if task is None or task.status != TaskStatus.AWAITING_APPROVAL.value:
            raise PermissionError("Task is not awaiting this plan decision")

        if approval.status == "approved":
            plan.status = "approved"
        elif approval.status == "rejected":
            plan.status = "rejected"
            transition_task(
                session,
                task_id=task.id,
                actor_id=approval.approved_by or "owner",
                target=TaskStatus.PLANNING,
                system=True,
                reason="task_plan_rejected",
            )
        else:
            raise ValueError("Task plan approval must be approved or rejected")

        append_audit_event(
            session,
            actor_id=approval.approved_by or "owner",
            project_id=task.project_id,
            action="task.plan.owner_decision",
            outcome=approval.status,
            details={
                "task_id": task.id,
                "plan_id": plan.id,
                "plan_revision": plan.revision,
                "plan_sha256": plan.plan_sha256,
                "approval_id": approval.id,
            },
        )
        session.flush()
        return plan


def consume_approved_task_plan(
    session: Session,
    *,
    approval_id: str,
) -> TaskPlan:
    """Consume the exact Owner-approved plan and move its task into the approved state."""
    with _transaction(session):
        plan = session.scalar(
            select(TaskPlan).where(TaskPlan.approval_id == approval_id).with_for_update()
        )
        if plan is None:
            raise LookupError("Task plan approval not found")
        if plan.status != "approved":
            raise PermissionError("Task plan has not been approved by an Owner")

        approval = session.scalar(
            select(ApprovalRecord).where(ApprovalRecord.id == approval_id).with_for_update()
        )
        if approval is None or approval.status != "approved":
            raise PermissionError("Matching Owner approval is not available")

        try:
            payload = json.loads(approval.payload_json)
        except (TypeError, ValueError) as exc:
            raise PermissionError("Approved plan payload is invalid") from exc
        if (
            payload.get("task_id") != plan.task_id
            or payload.get("plan_revision") != plan.revision
            or payload.get("plan_sha256") != plan.plan_sha256
        ):
            raise PermissionError("Approved payload does not match the persisted plan")

        task = session.scalar(
            select(Task).where(Task.id == plan.task_id).with_for_update()
        )
        if task is None or task.status != TaskStatus.AWAITING_APPROVAL.value:
            raise PermissionError("Task is not awaiting this approved plan")

        consume_approval_record(
            session,
            approval_id=approval.id,
            actor_id=approval.requested_by,
            project_id=task.project_id,
            action="task.execute",
            payload=payload,
        )
        transition_task(
            session,
            task_id=task.id,
            actor_id="agent:project_manager",
            target=TaskStatus.APPROVED,
            system=True,
            approval_id=approval.id,
        )
        plan.status = "accepted_for_execution"
        append_audit_event(
            session,
            actor_id="agent:project_manager",
            project_id=task.project_id,
            action="task.plan.accepted_for_execution",
            outcome="success",
            details={
                "task_id": task.id,
                "plan_id": plan.id,
                "plan_revision": plan.revision,
                "plan_sha256": plan.plan_sha256,
                "approval_id": approval.id,
            },
        )
        session.flush()
        return plan
