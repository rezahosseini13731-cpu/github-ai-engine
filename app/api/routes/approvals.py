import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_principal, get_db
from app.db.approval_store import decide_approval_record
from app.planning.service import apply_task_plan_approval_decision
from app.db.models import ApprovalRecord
from app.security.policy import Principal, authorize
from app.security.roles import Action


router = APIRouter(tags=["approvals"])


class ApprovalDecisionRequest(BaseModel):
    decision: str = Field(pattern="^(approved|rejected)$")


class ApprovalResponse(BaseModel):
    id: str
    project_id: str
    requested_by: str
    approved_by: str | None
    action: str
    payload: dict
    status: str
    expires_at: datetime


def _response(record: ApprovalRecord) -> ApprovalResponse:
    try:
        payload = json.loads(record.payload_json)
    except (TypeError, ValueError):
        raise HTTPException(status_code=500, detail="Approval payload is invalid")
    return ApprovalResponse(
        id=record.id,
        project_id=record.project_id,
        requested_by=record.requested_by,
        approved_by=record.approved_by,
        action=record.action,
        payload=payload,
        status=record.status,
        expires_at=record.expires_at,
    )


@router.get("/projects/{project_id}/approvals", response_model=list[ApprovalResponse])
def list_pending_approvals(
    project_id: str,
    principal: Principal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> list[ApprovalResponse]:
    if not authorize(principal, project_id, Action.APPROVE_ACTION).allowed:
        raise HTTPException(status_code=403, detail="Project Owner approval permission required")
    records = session.scalars(
        select(ApprovalRecord)
        .where(ApprovalRecord.project_id == project_id, ApprovalRecord.status == "pending")
        .order_by(ApprovalRecord.created_at.asc())
    ).all()
    return [_response(record) for record in records]


@router.post("/approvals/{approval_id}/decision", response_model=ApprovalResponse)
def decide_approval(
    approval_id: str,
    payload: ApprovalDecisionRequest,
    principal: Principal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> ApprovalResponse:
    record = session.get(ApprovalRecord, approval_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Approval request not found")
    if not authorize(principal, record.project_id, Action.APPROVE_ACTION).allowed:
        raise HTTPException(status_code=403, detail="Project Owner approval permission required")
    try:
        updated = decide_approval_record(
            session, approval_id=approval_id, approver_id=principal.user_id,
            decision=payload.decision,
        )
        apply_task_plan_approval_decision(session, approval=updated)
        session.commit()
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return _response(updated)
