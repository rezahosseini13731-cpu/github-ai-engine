import pytest

from app.security.approvals import (
    ApprovalStatus, consume_approval, create_approval_request, decide_approval,
)


def test_owner_approval_is_bound_to_exact_payload() -> None:
    request = create_approval_request(
        request_id="req-1", project_id="p1", requested_by="agent-1",
        action="create_pull_request", payload={"branch": "task-1", "files": ["a.py"]},
    )
    approved = decide_approval(request, owner_id="owner-1", decision=ApprovalStatus.APPROVED)
    consumed = consume_approval(approved, {"branch": "task-1", "files": ["a.py"]})
    assert consumed.status == ApprovalStatus.CONSUMED
    with pytest.raises(ValueError):
        consume_approval(consumed, {"branch": "task-1", "files": ["b.py"]})


def test_requester_cannot_approve_own_action() -> None:
    request = create_approval_request(
        request_id="req-2", project_id="p1", requested_by="owner-1",
        action="create_pull_request", payload={},
    )
    with pytest.raises(ValueError, match="cannot approve"):
        decide_approval(request, owner_id="owner-1", decision=ApprovalStatus.APPROVED)
