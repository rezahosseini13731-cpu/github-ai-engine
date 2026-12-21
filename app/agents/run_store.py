"""Persistence and budget accounting for specialist-agent runs.

This layer records agent lifecycle events. It does not invoke models or execute tools.
"""
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.contracts import AgentHandoff, AgentOutput
from app.agents.orchestrator import validate_output_for_handoff
from app.db.audit_store import append_audit_event
from app.db.models import AgentRun, Task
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


def start_agent_run(
    session: Session,
    *,
    task_id: str,
    agent_role: Role,
    provider: str,
    model: str,
) -> AgentRun:
    """Start one specialist run for a task that has already passed Owner approval."""
    if agent_role not in _SPECIALIST_ROLES:
        raise PermissionError("Only specialist roles may start agent runs")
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
        if task.status != TaskStatus.RUNNING.value:
            raise PermissionError("Agent result cannot be recorded for a non-running task")
        if handoff.task_id != task.id or handoff.project_id != task.project_id:
            raise PermissionError("Handoff is outside the agent run task/project scope")
        if run.agent_role != handoff.to_role.value:
            raise PermissionError("Handoff role does not match the persisted agent run")

        validate_output_for_handoff(output, handoff)
        if output.role.value != run.agent_role:
            raise PermissionError("Output role does not match the persisted agent run")

        updated_task = record_usage(
            session,
            task_id=task.id,
            actor_id=f"agent:{run.agent_role}",
            input_tokens=output.input_tokens,
            output_tokens=output.output_tokens,
            cost_usd=output.cost_usd,
        )
        run.input_tokens = output.input_tokens
        run.output_tokens = output.output_tokens
        run.cost_usd = output.cost_usd
        run.finished_at = datetime.now(timezone.utc)
        run.status = (
            "failed" if updated_task.status == TaskStatus.FAILED.value else output.status
        )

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
            },
        )
        session.flush()
        return run
