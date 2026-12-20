from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum
import hashlib
import json


class ApprovalStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CONSUMED = "consumed"


@dataclass(frozen=True)
class ApprovalRequest:
    request_id: str
    project_id: str
    requested_by: str
    action: str
    payload: dict
    payload_sha256: str
    status: ApprovalStatus
    created_at: datetime


def payload_digest(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def create_approval_request(
    *, request_id: str, project_id: str, requested_by: str, action: str, payload: dict
) -> ApprovalRequest:
    if not all((request_id, project_id, requested_by, action)):
        raise ValueError("Approval request identifiers and action are required")
    return ApprovalRequest(
        request_id=request_id,
        project_id=project_id,
        requested_by=requested_by,
        action=action,
        payload=dict(payload),
        payload_sha256=payload_digest(payload),
        status=ApprovalStatus.PENDING,
        created_at=datetime.now(timezone.utc),
    )


def decide_approval(
    request: ApprovalRequest, *, owner_id: str, decision: ApprovalStatus
) -> ApprovalRequest:
    if not owner_id:
        raise ValueError("Owner identity is required")
    if decision not in (ApprovalStatus.APPROVED, ApprovalStatus.REJECTED):
        raise ValueError("Decision must be approved or rejected")
    if request.status != ApprovalStatus.PENDING:
        raise ValueError("Only pending requests can be decided")
    if owner_id == request.requested_by:
        raise ValueError("Requester cannot approve their own action")
    return ApprovalRequest(
        **{**request.__dict__, "status": decision}
    )


def consume_approval(request: ApprovalRequest, payload: dict) -> ApprovalRequest:
    if request.status != ApprovalStatus.APPROVED:
        raise ValueError("Approval is not approved or has already been consumed")
    if payload_digest(payload) != request.payload_sha256:
        raise ValueError("Approved payload does not match requested payload")
    return ApprovalRequest(**{**request.__dict__, "status": ApprovalStatus.CONSUMED})
