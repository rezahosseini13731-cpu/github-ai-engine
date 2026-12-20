from datetime import datetime, timezone
from decimal import Decimal
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.audit_store import append_audit_event
from app.db.models import ApprovalRecord, Project, Task
from app.tasks.states import ALLOWED_TRANSITIONS, TaskStatus


def _transaction(session: Session):
    return session.begin_nested() if session.in_transaction() else session.begin()


def create_task(
    session: Session, *, project_id: str, title: str, description: str,
    requested_by: str, priority: int = 3, max_tokens: int | None = None,
    max_cost_usd: Decimal | None = None,
) -> Task:
    if not title.strip() or len(title.strip()) > 240:
        raise ValueError("Task title must contain 1 to 240 characters")
    if priority < 1 or priority > 5:
        raise ValueError("Task priority must be between 1 and 5")
    if max_tokens is not None and max_tokens < 1:
        raise ValueError("Token budget must be positive")
    if max_cost_usd is not None and max_cost_usd <= 0:
        raise ValueError("Cost budget must be positive")

    with _transaction(session):
        project = session.get(Project, project_id)
        if project is None or not project.enabled:
            raise LookupError("Project not found or disabled")
        task = Task(
            project_id=project_id,
            title=title.strip(),
            description=description,
            requested_by=requested_by,
            priority=priority,
            status=TaskStatus.QUEUED.value,
            max_tokens=max_tokens,
            max_cost_usd=max_cost_usd,
        )
        session.add(task)
        session.flush()
        append_audit_event(
            session, actor_id=requested_by, project_id=project_id,
            action="task.create", outcome="success",
            details={"task_id": task.id, "priority": priority},
        )
        session.flush()
        return task


def transition_task(
    session: Session, *, task_id: str, actor_id: str, target: TaskStatus,
    system: bool = False, approval_id: str | None = None, reason: str | None = None,
) -> Task:
    with _transaction(session):
        task = session.scalar(
            select(Task).where(Task.id == task_id).with_for_update()
        )
        if task is None:
            raise LookupError("Task not found")
        try:
            current = TaskStatus(task.status)
        except ValueError as exc:
            raise RuntimeError("Task has an unknown persisted status") from exc

        if target not in ALLOWED_TRANSITIONS[current]:
            raise ValueError(f"Invalid task transition: {current.value} -> {target.value}")
        if target in _SYSTEM_ONLY_TARGETS and not system:
            raise PermissionError("Only the orchestrator may perform this transition")

        if target in {TaskStatus.APPROVED, TaskStatus.REJECTED}:
            if not approval_id:
                raise PermissionError("A consumed Owner approval is required")
            approval = session.scalar(
                select(ApprovalRecord)
                .where(ApprovalRecord.id == approval_id)
                .with_for_update()
            )
            expected_status = "consumed" if target == TaskStatus.APPROVED else "rejected"
            if (
                approval is None
                or approval.project_id != task.project_id
                or approval.action != "task.execute"
                or approval.status != expected_status
            ):
                raise PermissionError("Matching Owner approval record is required")
            try:
                approval_payload = json.loads(approval.payload_json)
            except (TypeError, ValueError):
                raise PermissionError("Approval payload is invalid")
            if approval_payload.get("task_id") != task.id:
                raise PermissionError("Approval is not bound to this task")

        now = datetime.now(timezone.utc)
        task.status = target.value
        task.updated_at = now
        if target == TaskStatus.FAILED:
            task.failure_reason = (reason or "unspecified_failure")[:1000]
        append_audit_event(
            session, actor_id=actor_id, project_id=task.project_id,
            action="task.transition", outcome="success",
            details={
                "task_id": task.id,
                "from": current.value,
                "to": target.value,
                "reason": reason,
                "approval_id": approval_id,
            },
        )
        session.flush()
        return task


def record_usage(
    session: Session, *, task_id: str, actor_id: str,
    input_tokens: int, output_tokens: int, cost_usd: Decimal,
) -> Task:
    if input_tokens < 0 or output_tokens < 0 or cost_usd < 0:
        raise ValueError("Usage values cannot be negative")

    with _transaction(session):
        task = session.scalar(
            select(Task).where(Task.id == task_id).with_for_update()
        )
        if task is None:
            raise LookupError("Task not found")
        if TaskStatus(task.status) != TaskStatus.RUNNING:
            raise ValueError("Usage can only be recorded while a task is running")
        if TaskStatus(task.status) in {
            TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED,
            TaskStatus.REJECTED,
        }:
            raise ValueError("Cannot record usage for a terminal task")

        task.spent_tokens += input_tokens + output_tokens
        task.spent_cost_usd = Decimal(str(task.spent_cost_usd or 0)) + cost_usd
        exceeded_tokens = task.max_tokens is not None and task.spent_tokens > task.max_tokens
        exceeded_cost = (
            task.max_cost_usd is not None
            and task.spent_cost_usd > Decimal(str(task.max_cost_usd))
        )
        if exceeded_tokens or exceeded_cost:
            previous = task.status
            task.status = TaskStatus.FAILED.value
            task.failure_reason = "budget_exceeded"
            task.updated_at = datetime.now(timezone.utc)
            append_audit_event(
                session, actor_id=actor_id, project_id=task.project_id,
                action="task.budget_exceeded", outcome="blocked",
                details={
                    "task_id": task.id,
                    "previous_status": previous,
                    "spent_tokens": task.spent_tokens,
                    "spent_cost_usd": str(task.spent_cost_usd),
                },
            )
        else:
            task.updated_at = datetime.now(timezone.utc)
            append_audit_event(
                session, actor_id=actor_id, project_id=task.project_id,
                action="task.usage_recorded", outcome="success",
                details={
                    "task_id": task.id,
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "cost_usd": str(cost_usd),
                },
            )
        session.flush()
        return task
