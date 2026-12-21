import json
from decimal import Decimal

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_principal, get_db
from app.db.models import Task, TaskPlan
from app.planning.contracts import TaskPlanProposal
from app.planning.generator import build_planner_prompt, parse_planner_reply, PLANNER_SYSTEM_PROMPT
from app.planning.service import submit_task_plan
from app.providers.cloudflare import CloudflareWorkersAIProvider
from app.security.policy import Principal, authorize
from app.security.roles import Action
from app.tasks.service import record_usage, transition_task
from app.tasks.states import TaskStatus


router = APIRouter(tags=["task-plans"])


class TaskPlanResponse(BaseModel):
    id: str
    task_id: str
    revision: int
    plan: dict
    plan_sha256: str
    status: str
    approval_id: str
    planner_provider: str | None = None
    planner_model: str | None = None
    planner_input_tokens: int | None = None
    planner_output_tokens: int | None = None
    planner_cost_usd: Decimal | None = None


def _response(record: TaskPlan) -> TaskPlanResponse:
    return TaskPlanResponse(
        id=record.id,
        task_id=record.task_id,
        revision=record.revision,
        plan=json.loads(record.plan_json),
        plan_sha256=record.plan_sha256,
        status=record.status,
        approval_id=record.approval_id,
        planner_provider=record.planner_provider,
        planner_model=record.planner_model,
        planner_input_tokens=record.planner_input_tokens,
        planner_output_tokens=record.planner_output_tokens,
        planner_cost_usd=record.planner_cost_usd,
    )


def _authorize_task_planning(task: Task, principal: Principal) -> None:
    decision = authorize(principal, task.project_id, Action.PLAN_TASK)
    if not decision.allowed:
        raise HTTPException(status_code=403, detail="Task planning permission required")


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
    _authorize_task_planning(task, principal)
    try:
        plan, _approval = submit_task_plan(
            session,
            task_id=task_id,
            requested_by="agent:project_manager",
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


@router.post("/tasks/{task_id}/plan/generate", response_model=TaskPlanResponse, status_code=201)
async def generate_plan(
    task_id: str,
    principal: Principal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> TaskPlanResponse:
    task = session.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    _authorize_task_planning(task, principal)
    if task.status not in {TaskStatus.QUEUED.value, TaskStatus.PLANNING.value}:
        raise HTTPException(status_code=409, detail="Task is not in a planning state")
    if task.max_tokens is None or task.max_cost_usd is None:
        raise HTTPException(status_code=409, detail="Set explicit token and cost budgets before AI planning")

    if task.status == TaskStatus.QUEUED.value:
        transition_task(
            session, task_id=task.id, actor_id="agent:project_manager",
            target=TaskStatus.PLANNING, system=True,
        )
        session.commit()
        session.refresh(task)

    provider = CloudflareWorkersAIProvider()
    prompt = build_planner_prompt(
        task_title=task.title,
        task_description=task.description,
        max_tokens=max(0, task.max_tokens - task.spent_tokens),
        max_cost_usd=str(Decimal(str(task.max_cost_usd)) - Decimal(str(task.spent_cost_usd or 0))),
    )
    try:
        reply = await provider.generate(system=PLANNER_SYSTEM_PROMPT, prompt=prompt)
    except RuntimeError as exc:
        message = str(exc)
        status = 503 if "credentials are not configured" in message else 502
        raise HTTPException(status_code=status, detail=message)
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Cloudflare planner request failed")

    if reply.input_tokens is None or reply.output_tokens is None or reply.cost_usd is None:
        raise HTTPException(status_code=502, detail="Planner response did not include auditable usage")

    try:
        updated_task = record_usage(
            session,
            task_id=task_id,
            actor_id="agent:project_manager",
            input_tokens=reply.input_tokens,
            output_tokens=reply.output_tokens,
            cost_usd=reply.cost_usd,
        )
        session.commit()
    except (LookupError, ValueError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    if updated_task.status == TaskStatus.CANCELLED.value:
        raise HTTPException(
            status_code=409,
            detail="Task was cancelled while planning; model usage was recorded and no plan was submitted",
        )
    if updated_task.status == TaskStatus.FAILED.value:
        raise HTTPException(status_code=409, detail="Planner usage exceeded the task budget")

    try:
        proposal = parse_planner_reply(reply)
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    try:
        plan, _approval = submit_task_plan(
            session,
            task_id=task_id,
            requested_by="agent:project_manager",
            proposal=proposal,
            planner_provider=reply.provider,
            planner_model=reply.model,
            planner_input_tokens=reply.input_tokens,
            planner_output_tokens=reply.output_tokens,
            planner_cost_usd=reply.cost_usd,
        )
        session.commit()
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
