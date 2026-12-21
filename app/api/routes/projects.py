import os
import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_principal, get_db
from app.db.audit_store import append_audit_event
from app.db.models import Project, ProjectMembership, User
from app.security.policy import Principal, authorize, authorize_platform
from app.security.roles import Action, Role


router = APIRouter(prefix="/projects", tags=["projects"])
_PROJECT_ID = re.compile(r"^[a-z0-9][a-z0-9-]{1,62}[a-z0-9]$")
_REPOSITORY = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9_.-]{0,37}[A-Za-z0-9])?/[A-Za-z0-9](?:[A-Za-z0-9_.-]{0,98}[A-Za-z0-9])?$")
_BRANCH = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,198}$")


class ProjectCreateRequest(BaseModel):
    project_id: str = Field(min_length=3, max_length=64, pattern=r"^[a-z0-9][a-z0-9-]{1,62}[a-z0-9]$")
    name: str = Field(min_length=2, max_length=160)
    repository_full_name: str = Field(min_length=3, max_length=200)
    default_branch: str = Field(default="main", min_length=1, max_length=200)


class ProjectResponse(BaseModel):
    id: str
    name: str
    repository_full_name: str
    default_branch: str
    enabled: bool


class MembershipCreateRequest(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    role: Role


class MembershipResponse(BaseModel):
    user_id: str
    project_id: str
    role: Role


def _require_platform_owner(principal: Principal, action: Action) -> None:
    decision = authorize_platform(principal, action)
    if not decision.allowed:
        raise HTTPException(status_code=403, detail="Platform Owner permission required")


def _project_response(project: Project) -> ProjectResponse:
    return ProjectResponse(
        id=project.id,
        name=project.name,
        repository_full_name=project.repository_full_name,
        default_branch=project.default_branch,
        enabled=project.enabled,
    )


@router.get("", response_model=list[ProjectResponse])
def list_projects(
    principal: Principal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> list[ProjectResponse]:
    if principal.platform_owner:
        projects = session.scalars(
            select(Project).where(Project.enabled.is_(True)).order_by(Project.name)
        ).all()
    else:
        project_ids = list(principal.project_roles)
        if not project_ids:
            return []
        projects = session.scalars(
            select(Project)
            .where(Project.id.in_(project_ids), Project.enabled.is_(True))
            .order_by(Project.name)
        ).all()
    return [_project_response(project) for project in projects]


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: str,
    principal: Principal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> ProjectResponse:
    decision = authorize(principal, project_id, Action.VIEW_PROJECT)
    if not decision.allowed:
        raise HTTPException(status_code=403, detail="Project access denied")
    project = session.get(Project, project_id)
    if project is None or not project.enabled:
        raise HTTPException(status_code=404, detail="Project not found")
    return _project_response(project)


@router.post("", response_model=ProjectResponse, status_code=201)
def create_project(
    payload: ProjectCreateRequest,
    principal: Principal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> ProjectResponse:
    _require_platform_owner(principal, Action.MANAGE_PROJECTS)
    if not payload.name.strip():
        raise HTTPException(status_code=422, detail="Project name is required")
    repository = payload.repository_full_name.strip().lower()
    if not _REPOSITORY.fullmatch(repository):
        raise HTTPException(status_code=422, detail="Invalid GitHub repository name")
    allowlist = {
        item.strip().lower()
        for item in os.environ.get("GITHUB_ALLOWED_REPOSITORIES", "").split(",")
        if item.strip()
    }
    if repository not in allowlist:
        raise HTTPException(status_code=403, detail="Repository is not on the configured allowlist")
    if (
        not _BRANCH.fullmatch(payload.default_branch)
        or ".." in payload.default_branch
        or "//" in payload.default_branch
        or "@{" in payload.default_branch
        or payload.default_branch.endswith(("/", ".", ".lock"))
    ):
        raise HTTPException(status_code=422, detail="Invalid default branch")

    project = Project(
        id=payload.project_id,
        name=payload.name.strip(),
        repository_full_name=repository,
        default_branch=payload.default_branch,
        enabled=True,
    )
    try:
        session.add(project)
        session.flush()
        append_audit_event(
            session, actor_id=principal.user_id, project_id=project.id,
            action="project.create", outcome="success",
            details={"repository": repository},
        )
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=409, detail="Project ID or repository is already registered")
    return _project_response(project)


@router.post("/{project_id}/memberships", response_model=MembershipResponse, status_code=201)
def add_project_membership(
    project_id: str,
    payload: MembershipCreateRequest,
    principal: Principal = Depends(get_current_principal),
    session: Session = Depends(get_db),
) -> MembershipResponse:
    _require_platform_owner(principal, Action.MANAGE_USERS)
    project = session.get(Project, project_id)
    if project is None or not project.enabled:
        raise HTTPException(status_code=404, detail="Project not found")
    user = session.scalar(select(User).where(User.username == payload.username.strip().lower()))
    if user is None or not user.is_active:
        raise HTTPException(status_code=404, detail="Active user not found")
    membership = ProjectMembership(
        user_id=user.id,
        project_id=project.id,
        role=payload.role.value,
    )
    try:
        session.add(membership)
        session.flush()
        append_audit_event(
            session, actor_id=principal.user_id, project_id=project.id,
            action="project.membership.create", outcome="success",
            details={"user_id": user.id, "role": payload.role.value},
        )
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=409, detail="User already has a role in this project")
    return MembershipResponse(user_id=user.id, project_id=project.id, role=payload.role)
