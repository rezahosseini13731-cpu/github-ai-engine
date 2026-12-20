from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import StrEnum
import hashlib
import json

from app.security.policy import Principal
from app.security.roles import Role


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
    payload_json: str
    payload_sha256: str
    status: ApprovalStatus
    created_at: datetime
    expires_at: datetime


def _canonical_payload(payload: dict) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def payload_digest(payload: dict) -> str:
    return hashlib.sha256(_canonical_payload(payload).encode("utf-8")).hexdigest()


def create_approval_request(
    *, request_id: str, project_id: str, requested_by: str, action: str,
    payload: dict, ttl_minutes: int = 15,
) -> ApprovalRequest:
    if not all((request_id, project_id, requested_by, action)):
        raise ValueError("Approval request identifiers and action are required")
    if ttl_minutes < 1 or ttl_minutes > 60:
        raise ValueError("Approval expiry must be between 1 and 60 minutes")
    now = datetime.now(timezone.utc)
    return ApprovalRequest(
        request_id=request_id,
        project_id=project_id,
        requested_by=requested_by,
        action=action,
        payload_json=_canonical_payload(payload),
        payload_sha256=payload_digest(payload),
        status=ApprovalStatus.PENDING,
        created_at=now,
        expires_at=now + timedelta(minutes=ttl_minutes),
    )


def decide_approval(
    request: ApprovalRequest, *, approver: Principal, decision: ApprovalStatus
) -> ApprovalRequest:
    if not approver.active or approver.project_roles.get(request.project_id) != Role.OWNER:
        raise PermissionError("An active Owner identity is required")
    if request.project_id not in approver.project_ids:
        raise PermissionError("Owner is not authorized for this project")
    if approver.user_id == request.requested_by:
        raise PermissionError("Requester cannot approve their own action")
    if decision not in (ApprovalStatus.APPROVED, ApprovalStatus.REJECTED):
        raise ValueError("Decision must be approved or rejected")
    if request.status != ApprovalStatus.PENDING:
        raise ValueError("Only pending requests can be decided")
    if datetime.now(timezone.utc) >= request.expires_at:
        raise ValueError("Approval request has expired")
    return ApprovalRequest(**{**request.__dict__, "status": decision})


def consume_approval(
    request: ApprovalRequest, *, project_id: str, action: str, payload: dict
) -> ApprovalRequest:
    if request.status != ApprovalStatus.APPROVED:
        raise ValueError("Approval is not approved or has already been consumed")
    if datetime.now(timezone.utc) >= request.expires_at:
        raise ValueError("Approval request has expired")
    if project_id != request.project_id or action != request.action:
        raise ValueError("Approved project or action does not match")
    if payload_digest(payload) != request.payload_sha256:
        raise ValueError("Approved payload does not match requested payload")
    return ApprovalRequest(**{**request.__dict__, "status": ApprovalStatus.CONSUMED})
