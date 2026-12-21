"""Persistence and budget accounting for specialist-agent runs.

This layer records agent lifecycle events. It does not invoke models or execute tools.
"""
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.contracts import AgentHandoff, AgentOutput
from app.agents.orchestrator import (
    validate_handoff_for_task,
    validate_output_identity,
)
from app.db.audit_store import append_audit_event
from app.db.models import AgentRun, Project, Task
from app.security.roles import Role
from app.tasks.service import record_usage
from app.tasks.states import TaskStatus


_SPECIALIST_ROLES = frozenset({
    Role.PROJECT_MANAGER,
    Role.DEVELOPER,
    Role.QA,
    Role.SECURITY,
})


def _transaction(session: Session):
    return session.begin_nested() if session.in_transaction() else session.begin()


def _handoff_digest(handoff: AgentHandoff) -> str:
    payload = json.dumps(
        handoff.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def start_agent_run(
    session: Session,
    *,
    task_id: str,
    agent_role: Role,
    expected_from_role: Role,
    handoff: AgentHandoff,
    provider: str,
    model: str,
) -> AgentRun:
    """Start one specialist run after validating its exact handoff and task budget."""
    if agent_role not in _SPECIALIST_ROLES:
        raise PermissionError("Only specialist roles may start agent runs")
    if handoff.to_role != agent_role:
        raise PermissionError("Handoff target does not match the requested agent role")
    if not provider.strip() or len(provider) > 64:
        raise ValueError("Provider name must contain 1 to 64 characters")
    if not model.strip() or len(model) > 160:
        raise ValueError("Model name must contain 1 to 160 characters")

    with _transaction(session):
        task = session.scalar(
            select(Task).where(Task.id == task_id).with_for_update()
        )
        if task is None:
            raise LookupError("Task not found")
        if task.status != TaskStatus.RUNNING.value:
            raise PermissionError("Agent runs require an Owner-approved running task")
        project = session.get(Project, task.project_id)
        if project is None or not project.enabled:
            raise PermissionError("Agent runs are disabled for this project")

        remaining_tokens = (
            None if task.max_tokens is None
            else max(0, task.max_tokens - task.spent_tokens)
        )
        remaining_cost = (
            None if task.max_cost_usd is None
            else Decimal(str(task.max_cost_usd)) - Decimal(str(task.spent_cost_usd or 0))
        )
        validate_handoff_for_task(
            handoff,
            task_id=task.id,
            project_id=task.project_id,
            current_role=expected_from_role,
            remaining_tokens=remaining_tokens,
            remaining_cost_usd=remaining_cost,
        )

        active_run = session.scalar(
            select(AgentRun.id).where(
                AgentRun.task_id == task_id,
                AgentRun.status.in_(("queued", "running")),
            ).with_for_update()
        )
        if active_run is not None:
            raise PermissionError("A specialist run is already active for this task")

        run = AgentRun(
            task_id=task_id,
            agent_role=agent_role.value,
            provider=provider.strip(),
            model=model.strip(),
            handoff_sha256=_handoff_digest(handoff),
            status="running",
            started_at=datetime.now(timezone.utc),
        )
        session.add(run)
        session.flush()
        append_audit_event(
            session,
            actor_id=f"agent:{agent_role.value}",
            project_id=task.project_id,
            action="agent_run.started",
            outcome="success",
            details={
                "agent_run_id": run.id,
                "task_id": task.id,
                "agent_role": agent_role.value,
                "provider": provider.strip(),
                "model": model.strip(),
                "handoff_sha256": run.handoff_sha256,
            },
        )
        session.flush()
        return run


def finish_agent_run(
    session: Session,
    *,
    run_id: str,
    handoff: AgentHandoff,
    output: AgentOutput,
) -> AgentRun:
    """Validate, account for usage, and persist the result of a running agent."""
    with _transaction(session):
        run = session.scalar(
            select(AgentRun).where(AgentRun.id == run_id).with_for_update()
        )
        if run is None:
            raise LookupError("Agent run not found")
        if run.status != "running":
            raise ValueError("Only a running agent run can be completed")

        task = session.scalar(
            select(Task).where(Task.id == run.task_id).with_for_update()
        )
        if task is None:
            raise LookupError("Agent task not found")
        if task.status not in {TaskStatus.RUNNING.value, TaskStatus.CANCELLED.value}:
            raise PermissionError("Agent result cannot be recorded for this task state")
        if handoff.task_id != task.id or handoff.project_id != task.project_id:
            raise PermissionError("Handoff is outside the agent run task/project scope")
        if run.agent_role != handoff.to_role.value:
            raise PermissionError("Handoff role does not match the persisted agent run")
        if run.handoff_sha256 != _handoff_digest(handoff):
            raise PermissionError("Handoff payload changed after the agent run started")

        validate_output_identity(output, handoff)
        if output.role.value != run.agent_role:
            raise PermissionError("Output role does not match the persisted agent run")

        run_budget_exceeded = (
            output.input_tokens + output.output_tokens > handoff.max_tokens
            or output.cost_usd > handoff.max_cost_usd
        )
        updated_task = record_usage(
            session,
            task_id=task.id,
            actor_id=f"agent:{run.agent_role}",
            input_tokens=output.input_tokens,
            output_tokens=output.output_tokens,
            cost_usd=output.cost_usd,
        )
        if run_budget_exceeded and updated_task.status != TaskStatus.FAILED.value:
            updated_task.status = TaskStatus.FAILED.value
            updated_task.failure_reason = "agent_run_budget_exceeded"
            updated_task.updated_at = datetime.now(timezone.utc)

        run.input_tokens = output.input_tokens
        run.output_tokens = output.output_tokens
        run.cost_usd = output.cost_usd
        run.finished_at = datetime.now(timezone.utc)
        if updated_task.status == TaskStatus.CANCELLED.value:
            run.status = "cancelled"
        elif run_budget_exceeded or updated_task.status == TaskStatus.FAILED.value:
            run.status = "failed"
        else:
            run.status = output.status

        append_audit_event(
            session,
            actor_id=f"agent:{run.agent_role}",
            project_id=task.project_id,
            action="agent_run.finished",
            outcome=run.status,
            details={
                "agent_run_id": run.id,
                "task_id": task.id,
                "agent_role": run.agent_role,
                "input_tokens": output.input_tokens,
                "output_tokens": output.output_tokens,
                "cost_usd": str(Decimal(str(output.cost_usd))),
                "summary": output.summary[:1000],
                "task_status": updated_task.status,
                "run_budget_exceeded": run_budget_exceeded,
            },
        )
        session.flush()
        return run
