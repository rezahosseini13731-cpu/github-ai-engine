from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_principal, get_db
from app.db.models import Task
from app.security.policy import Principal, authorize
from app.security.roles import Action
from app.tasks.service import create_task, transition_task
from app.tasks.states import TaskStatus


router = APIRouter(tags=["tasks"])


class TaskCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    description: str = Field(default="", max_length=20000)
    priority: int = Field(default=3, ge=1, le=5)
    max_tokens: int | None = Field(default=None, ge=1)
    max_cost_usd: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=4)


class TaskCancelRequest(BaseModel):
    reason: str = Field(default="cancelled_by_owner", max_length=500)


class TaskResponse(BaseModel):
    id: str
    project_id: str
    title: str
    description: str
    status: str
    priority: int
    max_tokens: int | None
    spent_tokens: int
    max_cost_usd: Decimal | None
    spent_cost_usd: Decimal
    failure_reason: str | None


def _response(task: Task) -> TaskResponse:
    return TaskResponse(
        id=task.id,
        project_id=task.project_id,
        title=task.title,
        description=task.description,
        status=task.status,
        priority=task.priority,
        max_tokens=task.max_tokens,
        spent_tokens=task.spent_tokens,
        max_cost_usd=task.max_cost_usd,
        spent_cost_usd=task.spent_cost_usd,
        failure_reason=task.failure_reason,
    )


@router.post("/projects/{project_id}/tasks", response_model=TaskResponse, status_code=201)
def create_project_task(
    project_id: str,
    payload: TaskCreateRequest,
    principal: Principal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> TaskResponse:
    decision = authorize(principal, project_id, Action.PLAN_TASK)
    if not decision.allowed:
        raise HTTPException(status_code=403, detail="Task planning permission required")
    try:
        task = create_task(
            session,
            project_id=project_id,
            title=payload.title,
            description=payload.description,
            requested_by=principal.user_id,
            priority=payload.priority,
            max_tokens=payload.max_tokens,
            max_cost_usd=payload.max_cost_usd,
        )
        session.commit()
    except LookupError:
        raise HTTPException(status_code=404, detail="Project not found")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return _response(task)


@router.get("/projects/{project_id}/tasks", response_model=list[TaskResponse])
def list_project_tasks(
    project_id: str,
    principal: Principal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> list[TaskResponse]:
    if not authorize(principal, project_id, Action.VIEW_PROJECT).allowed:
        raise HTTPException(status_code=403, detail="Project access denied")
    tasks = session.scalars(
        select(Task).where(Task.project_id == project_id).order_by(Task.created_at.desc())
    ).all()
    return [_response(task) for task in tasks]


@router.post("/tasks/{task_id}/cancel", response_model=TaskResponse)
def cancel_task(
    task_id: str,
    payload: TaskCancelRequest,
    principal: Principal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> TaskResponse:
    task = session.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    if not authorize(principal, task.project_id, Action.CANCEL_TASK).allowed:
        raise HTTPException(status_code=403, detail="Task cancellation permission required")
    try:
        updated = transition_task(
            session, task_id=task_id, actor_id=principal.user_id,
            target=TaskStatus.CANCELLED, reason=payload.reason,
        )
        session.commit()
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return _response(updated)
