from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.agents.contracts import AgentHandoff, AgentOutput
from app.agents.orchestrator import (
    validate_handoff_for_task,
    validate_next_handoff,
    validate_output_for_handoff,
)
from app.security.roles import Role


def make_handoff(**overrides) -> AgentHandoff:
    values = {
        "task_id": "task-1",
        "project_id": "project-1",
        "from_role": Role.PROJECT_MANAGER,
        "to_role": Role.DEVELOPER,
        "step_id": "step-1",
        "instructions": "Implement the approved small change.",
        "acceptance_criteria": ("Unit tests pass",),
        "context_sha256": "a" * 64,
        "max_tokens": 10000,
        "max_cost_usd": Decimal("1.00"),
    }
    values.update(overrides)
    return AgentHandoff(**values)


def make_output(**overrides) -> AgentOutput:
    values = {
        "task_id": "task-1",
        "project_id": "project-1",
        "step_id": "step-1",
        "context_sha256": "a" * 64,
        "role": Role.DEVELOPER,
        "status": "succeeded",
        "summary": "Implementation complete.",
        "input_tokens": 100,
        "output_tokens": 200,
        "cost_usd": Decimal("0.10"),
    }
    values.update(overrides)
    return AgentOutput(**values)


def test_project_manager_can_handoff_to_developer() -> None:
    handoff = make_handoff()
    assert handoff.to_role == Role.DEVELOPER


def test_developer_cannot_handoff_to_owner() -> None:
    with pytest.raises(ValidationError):
        make_handoff(from_role=Role.DEVELOPER, to_role=Role.OWNER)


@pytest.mark.parametrize(
    "path",
    ["../secret.txt", "/etc/passwd", "src\\..\\secret", "", ".", "src/./file", "src//file", "C:/secret.txt"],
)
def test_agent_output_rejects_paths_outside_workspace(path: str) -> None:
    with pytest.raises(ValidationError):
        make_output(changed_paths=(path,))


def test_agent_output_rejects_unauthorized_next_role() -> None:
    with pytest.raises(ValidationError):
        make_output(next_role=Role.OWNER)


def test_agent_output_rejects_unexpected_side_effect_fields() -> None:
    with pytest.raises(ValidationError):
        make_output(merge=True)


def test_human_owner_cannot_impersonate_specialist_agent() -> None:
    with pytest.raises(ValidationError):
        make_output(role=Role.OWNER)


def test_blocked_agent_cannot_request_handoff() -> None:
    with pytest.raises(ValidationError):
        make_output(status="blocked", next_role=Role.QA)


def test_handoff_is_bound_to_active_task_project_sender_and_budget() -> None:
    handoff = make_handoff()
    assert validate_handoff_for_task(
        handoff,
        task_id="task-1",
        project_id="project-1",
        current_role=Role.PROJECT_MANAGER,
        remaining_tokens=12000,
        remaining_cost_usd=Decimal("1.20"),
    ) is handoff


@pytest.mark.parametrize(
    "kwargs",
    [
        {"task_id": "another-task", "project_id": "project-1", "current_role": Role.PROJECT_MANAGER},
        {"task_id": "task-1", "project_id": "another-project", "current_role": Role.PROJECT_MANAGER},
        {"task_id": "task-1", "project_id": "project-1", "current_role": Role.QA},
    ],
)
def test_handoff_rejects_scope_or_sender_mismatch(kwargs: dict) -> None:
    with pytest.raises(PermissionError):
        validate_handoff_for_task(
            make_handoff(),
            remaining_tokens=20000,
            remaining_cost_usd=Decimal("2.00"),
            **kwargs,
        )


def test_handoff_rejects_exceeding_remaining_budgets() -> None:
    with pytest.raises(PermissionError):
        validate_handoff_for_task(
            make_handoff(),
            task_id="task-1",
            project_id="project-1",
            current_role=Role.PROJECT_MANAGER,
            remaining_tokens=9999,
            remaining_cost_usd=Decimal("2.00"),
        )
    with pytest.raises(PermissionError):
        validate_handoff_for_task(
            make_handoff(),
            task_id="task-1",
            project_id="project-1",
            current_role=Role.PROJECT_MANAGER,
            remaining_tokens=12000,
            remaining_cost_usd=Decimal("0.99"),
        )


def test_output_must_match_exact_handoff_identity_and_context() -> None:
    handoff = make_handoff()
    output = make_output()
    assert validate_output_for_handoff(output, handoff) is output
    with pytest.raises(PermissionError):
        validate_output_for_handoff(make_output(task_id="task-2"), handoff)
    with pytest.raises(PermissionError):
        validate_output_for_handoff(make_output(project_id="project-2"), handoff)
    with pytest.raises(PermissionError):
        validate_output_for_handoff(make_output(step_id="step-2"), handoff)
    with pytest.raises(PermissionError):
        validate_output_for_handoff(make_output(context_sha256="b" * 64), handoff)
    with pytest.raises(PermissionError):
        validate_output_for_handoff(make_output(role=Role.QA), handoff)


def test_output_cannot_exceed_handoff_budget() -> None:
    handoff = make_handoff(max_tokens=250, max_cost_usd=Decimal("0.05"))
    with pytest.raises(PermissionError):
        validate_output_for_handoff(
            make_output(input_tokens=200, output_tokens=100), handoff
        )
    with pytest.raises(PermissionError):
        validate_output_for_handoff(make_output(cost_usd=Decimal("0.06")), handoff)


def test_next_handoff_must_match_output_role_and_requested_next_role() -> None:
    output = make_output(next_role=Role.QA)
    next_handoff = make_handoff(
        from_role=Role.DEVELOPER,
        to_role=Role.QA,
        step_id="step-2",
        context_sha256="b" * 64,
    )
    assert validate_next_handoff(output, next_handoff) is next_handoff
    with pytest.raises(PermissionError):
        validate_next_handoff(output, make_handoff(from_role=Role.DEVELOPER, to_role=Role.SECURITY))
    with pytest.raises(PermissionError):
        validate_next_handoff(output, make_handoff())
