from dataclasses import replace
from datetime import timedelta, timezone, datetime

import pytest

from app.security.approvals import (
    ApprovalStatus, consume_approval, create_approval_request, decide_approval,
)
from app.security.policy import Principal
from app.security.roles import Role


def owner(user_id: str = "owner-1") -> Principal:
    return Principal(user_id, Role.OWNER, frozenset({"p1"}))


def test_owner_approval_is_bound_to_exact_payload_and_one_time() -> None:
    request = create_approval_request(
        request_id="req-1", project_id="p1", requested_by="agent-1",
        action="create_pull_request", payload={"branch": "task-1", "files": ["a.py"]},
    )
    approved = decide_approval(request, approver=owner(), decision=ApprovalStatus.APPROVED)
    consumed = consume_approval(
        approved, project_id="p1", action="create_pull_request",
        payload={"branch": "task-1", "files": ["a.py"]},
    )
    assert consumed.status == ApprovalStatus.CONSUMED
    with pytest.raises(ValueError):
        consume_approval(
            consumed, project_id="p1", action="create_pull_request",
            payload={"branch": "task-1", "files": ["b.py"]},
        )


def test_only_active_project_owner_can_approve() -> None:
    request = create_approval_request(
        request_id="req-2", project_id="p1", requested_by="agent-1",
        action="create_pull_request", payload={},
    )
    developer = Principal("dev-1", Role.DEVELOPER, frozenset({"p1"}))
    wrong_project_owner = Principal("owner-2", Role.OWNER, frozenset({"p2"}))
    with pytest.raises(PermissionError):
        decide_approval(request, approver=developer, decision=ApprovalStatus.APPROVED)
    with pytest.raises(PermissionError):
        decide_approval(request, approver=wrong_project_owner, decision=ApprovalStatus.APPROVED)


def test_requester_cannot_approve_own_action() -> None:
    request = create_approval_request(
        request_id="req-3", project_id="p1", requested_by="owner-1",
        action="create_pull_request", payload={},
    )
    with pytest.raises(PermissionError, match="own action"):
        decide_approval(request, approver=owner(), decision=ApprovalStatus.APPROVED)


def test_expired_approval_cannot_be_used() -> None:
    request = create_approval_request(
        request_id="req-4", project_id="p1", requested_by="agent-1",
        action="create_pull_request", payload={},
    )
    expired = replace(request, expires_at=datetime.now(timezone.utc) - timedelta(seconds=1))
    with pytest.raises(ValueError, match="expired"):
        decide_approval(expired, approver=owner(), decision=ApprovalStatus.APPROVED)


def test_approval_cannot_be_replayed_for_another_action_or_project() -> None:
    request = create_approval_request(
        request_id="req-5", project_id="p1", requested_by="agent-1",
        action="create_pull_request", payload={"branch": "task-5"},
    )
    approved = decide_approval(request, approver=owner(), decision=ApprovalStatus.APPROVED)
    with pytest.raises(ValueError, match="project or action"):
        consume_approval(
            approved, project_id="p2", action="create_pull_request",
            payload={"branch": "task-5"},
        )
    with pytest.raises(ValueError, match="project or action"):
        consume_approval(
            approved, project_id="p1", action="merge_pull_request",
            payload={"branch": "task-5"},
        )
