from datetime import datetime, timezone
import hashlib
import json
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.audit_store import append_audit_event
from app.db.models import ApprovalRecord, ProjectMembership, User
from app.security.roles import Role


def _transaction(session: Session):
    return session.begin_nested() if session.in_transaction() else session.begin()


def _canonical_payload(payload: dict) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _digest(payload_json: str) -> str:
    return hashlib.sha256(payload_json.encode("utf-8")).hexdigest()


def create_approval_record(
    session: Session, *, project_id: str, requested_by: str, action: str,
    payload: dict, expires_at: datetime,
) -> ApprovalRecord:
    if not all((project_id, requested_by, action)):
        raise ValueError("Project, requester, and action are required")
    now = datetime.now(timezone.utc)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        raise ValueError("Approval expiry must be in the future")
    payload_json = _canonical_payload(payload)
    record = ApprovalRecord(
        id=str(uuid.uuid4()),
        project_id=project_id,
        requested_by=requested_by,
        action=action,
        payload_json=payload_json,
        payload_sha256=_digest(payload_json),
        status="pending",
        created_at=now,
        expires_at=expires_at,
    )
    with _transaction(session):
        session.add(record)
        session.flush()
        append_audit_event(
            session, actor_id=requested_by, project_id=project_id,
            action="approval.create", outcome="success",
            details={"approval_id": record.id, "action": action, "payload_sha256": record.payload_sha256},
        )
    return record


def decide_approval_record(
    session: Session, *, approval_id: str, approver_id: str, decision: str,
) -> ApprovalRecord:
    if decision not in {"approved", "rejected"}:
        raise ValueError("Decision must be approved or rejected")

    with _transaction(session):
        record = session.scalar(
            select(ApprovalRecord)
            .where(ApprovalRecord.id == approval_id)
            .with_for_update()
        )
        if record is None:
            raise LookupError("Approval request not found")
        if record.requested_by == approver_id:
            raise PermissionError("Requester cannot approve their own action")
        approver = session.get(User, approver_id)
        platform_owner = bool(
            approver is not None and approver.is_active and approver.is_platform_owner
        )
        owner_membership = session.scalar(
            select(ProjectMembership.id)
            .join(User, User.id == ProjectMembership.user_id)
            .where(
                ProjectMembership.user_id == approver_id,
                ProjectMembership.project_id == record.project_id,
                ProjectMembership.role == Role.OWNER.value,
                User.is_active.is_(True),
            )
        )
        if not platform_owner and owner_membership is None:
            raise PermissionError("An active Owner membership is required")
        if record.status != "pending":
            raise ValueError("Only pending approval requests can be decided")
        now = datetime.now(timezone.utc)
        expires_at = record.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if now >= expires_at:
            raise ValueError("Approval request has expired")
        record.status = decision
        record.approved_by = approver_id
        record.decided_at = now
        append_audit_event(
            session, actor_id=approver_id, project_id=record.project_id,
            action="approval.decision", outcome=decision,
            details={"approval_id": record.id, "requested_action": record.action},
        )
        session.flush()
        return record


def consume_approval_record(
    session: Session, *, approval_id: str, actor_id: str,
    project_id: str, action: str, payload: dict,
) -> ApprovalRecord:
    with _transaction(session):
        record = session.scalar(
            select(ApprovalRecord)
            .where(ApprovalRecord.id == approval_id)
            .with_for_update()
        )
        if record is None:
            raise LookupError("Approval request not found")
        if record.status != "approved":
            raise ValueError("Approval is not approved or has already been consumed")
        now = datetime.now(timezone.utc)
        expires_at = record.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if now >= expires_at:
            raise ValueError("Approval request has expired")
        if actor_id != record.requested_by:
            raise PermissionError("Only the requesting actor can consume this approval")
        if record.project_id != project_id or record.action != action:
            raise ValueError("Approved project or action does not match")
        payload_json = _canonical_payload(payload)
        if _digest(payload_json) != record.payload_sha256:
            raise ValueError("Approved payload does not match requested payload")
        record.status = "consumed"
        record.consumed_at = now
        append_audit_event(
            session, actor_id=actor_id, project_id=record.project_id,
            action="approval.consume", outcome="success",
            details={"approval_id": record.id, "requested_action": record.action},
        )
        session.flush()
        return record
