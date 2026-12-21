"""Deterministic validation gates for specialist-agent handoffs.

This module does not invoke an LLM or execute code. It validates the identity,
scope, routing, and budget of messages before a future runtime adapter may act.
"""
from decimal import Decimal

from app.agents.contracts import AgentHandoff, AgentOutput
from app.security.roles import Role


def validate_handoff_for_task(
    handoff: AgentHandoff,
    *,
    task_id: str,
    project_id: str,
    current_role: Role,
    remaining_tokens: int | None,
    remaining_cost_usd: Decimal | None,
) -> AgentHandoff:
    """Bind a handoff to the active task, project, sender, and remaining budget."""
    if handoff.task_id != task_id or handoff.project_id != project_id:
        raise PermissionError("Agent handoff is outside the active task/project scope")
    if handoff.from_role != current_role:
        raise PermissionError("Agent handoff sender does not match the active agent")
    if remaining_tokens is not None and handoff.max_tokens > remaining_tokens:
        raise PermissionError("Agent handoff exceeds the remaining task token budget")
    if remaining_cost_usd is not None and handoff.max_cost_usd > remaining_cost_usd:
        raise PermissionError("Agent handoff exceeds the remaining task cost budget")
    return handoff


def validate_output_identity(
    output: AgentOutput,
    handoff: AgentHandoff,
) -> AgentOutput:
    """Validate task, project, step, context, and assigned-role identity."""
    if output.task_id != handoff.task_id or output.project_id != handoff.project_id:
        raise PermissionError("Agent output is outside the authorized task/project scope")
    if output.step_id != handoff.step_id or output.context_sha256 != handoff.context_sha256:
        raise PermissionError("Agent output does not match the authorized step/context")
    if output.role != handoff.to_role:
        raise PermissionError("Agent output role does not match the assigned specialist")
    return output


def validate_output_for_handoff(
    output: AgentOutput,
    handoff: AgentHandoff,
) -> AgentOutput:
    """Validate identity and per-run usage ceilings."""
    validate_output_identity(output, handoff)
    if output.input_tokens + output.output_tokens > handoff.max_tokens:
        raise PermissionError("Agent output exceeded its token budget")
    if output.cost_usd > handoff.max_cost_usd:
        raise PermissionError("Agent output exceeded its cost budget")
    return output


def validate_next_handoff(
    output: AgentOutput,
    next_handoff: AgentHandoff,
) -> AgentHandoff:
    """Permit only the next role explicitly requested by a validated agent output."""
    if output.next_role is None or next_handoff.to_role != output.next_role:
        raise PermissionError("Next handoff does not match the validated agent output")
    if next_handoff.from_role != output.role:
        raise PermissionError("Next handoff sender does not match the completed agent")
    if next_handoff.task_id != output.task_id or next_handoff.project_id != output.project_id:
        raise PermissionError("Next handoff changed task/project scope")
    return next_handoff
