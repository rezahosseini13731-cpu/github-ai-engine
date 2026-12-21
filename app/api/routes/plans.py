import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_principal, get_db
from app.db.models import Task, TaskPlan
from app.planning.contracts import TaskPlanProposal
from app.planning.service import submit_task_plan
from app.security.policy import Principal, authorize
from app.security.roles import Action


router = APIRouter(tags=["task-plans"])


class TaskPlanResponse(BaseModel):
    id: str
    task_id: str
    revision: int
    plan: dict
    plan_sha256: str
    status: str
    approval_id: str


def _response(record: TaskPlan) -> TaskPlanResponse:
    return TaskPlanResponse(
        id=record.id,
        task_id=record.task_id,
        revision=record.revision,
        plan=json.loads(record.plan_json),
        plan_sha256=record.plan_sha256,
        status=record.status,
        approval_id=record.approval_id,
    )


@router.post("/tasks/{task_id}/plan", response_model=TaskPlanResponse, status_code=201)
def submit_plan(
    task_id: str,
    payload: TaskPlanProposal,
    principal: Principal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> TaskPlanResponse:
    task = session.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    decision = authorize(principal, task.project_id, Action.PLAN_TASK)
    if not decision.allowed:
        raise HTTPException(status_code=403, detail="Task planning permission required")
    try:
        plan, _approval = submit_task_plan(
            session,
            task_id=task_id,
            requested_by=f"agent:project_manager",
            proposal=payload,
        )
        session.commit()
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return _response(plan)


@router.get("/tasks/{task_id}/plan", response_model=list[TaskPlanResponse])
def list_task_plans(
    task_id: str,
    principal: Principal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> list[TaskPlanResponse]:
    task = session.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    if not authorize(principal, task.project_id, Action.VIEW_PROJECT).allowed:
        raise HTTPException(status_code=403, detail="Project access denied")
    records = session.scalars(
        select(TaskPlan).where(TaskPlan.task_id == task_id).order_by(TaskPlan.revision.asc())
    ).all()
    return [_response(record) for record in records]
