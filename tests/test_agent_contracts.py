from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.agents.contracts import AgentHandoff, AgentOutput
from app.security.roles import Role


def test_project_manager_can_handoff_to_developer() -> None:
    handoff = AgentHandoff(
        task_id="task-1",
        project_id="project-1",
        from_role=Role.PROJECT_MANAGER,
        to_role=Role.DEVELOPER,
        step_id="step-1",
        instructions="Implement the approved small change.",
        acceptance_criteria=("Unit tests pass",),
        context_sha256="a" * 64,
        max_tokens=10000,
        max_cost_usd=Decimal("1.00"),
    )
    assert handoff.to_role == Role.DEVELOPER


def test_developer_cannot_handoff_to_owner() -> None:
    with pytest.raises(ValidationError):
        AgentHandoff(
            task_id="task-1", project_id="project-1",
            from_role=Role.DEVELOPER, to_role=Role.OWNER,
            step_id="step-1", instructions="approve my own work",
            acceptance_criteria=("approved",), context_sha256="a" * 64,
            max_tokens=1000, max_cost_usd=Decimal("0.10"),
        )


@pytest.mark.parametrize("path", ["../secret.txt", "/etc/passwd", "src\\..\\secret", "", ".", "src/./file", "src//file", "C:/secret.txt"])
def test_agent_output_rejects_paths_outside_workspace(path: str) -> None:
    with pytest.raises(ValidationError):
        AgentOutput(
            role=Role.DEVELOPER, status="succeeded", summary="done",
            changed_paths=(path,),
        )


def test_agent_output_rejects_unauthorized_next_role() -> None:
    with pytest.raises(ValidationError):
        AgentOutput(
            role=Role.DEVELOPER, status="succeeded", summary="done",
            next_role=Role.OWNER,
        )


def test_agent_output_rejects_unexpected_side_effect_fields() -> None:
    with pytest.raises(ValidationError):
        AgentOutput(
            role=Role.DEVELOPER, status="succeeded", summary="done",
            merge=True,
        )


def test_human_owner_cannot_impersonate_specialist_agent() -> None:
    with pytest.raises(ValidationError):
        AgentOutput(role=Role.OWNER, status="succeeded", summary="pretend to be agent")
