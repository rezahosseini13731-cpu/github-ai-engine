from collections.abc import Generator
from datetime import datetime, timezone

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import Project, ProjectMembership, RevokedToken, User
from app.db.session import build_engine, build_session_factory
from app.security.auth import AuthenticationError, decode_access_token
from app.security.policy import Principal
from app.security.roles import Role


_engine = build_engine()
_SessionFactory = build_session_factory(_engine)
_bearer = HTTPBearer(auto_error=False)


def get_db() -> Generator[Session, None, None]:
    with _SessionFactory() as session:
        yield session


def get_current_token_claims(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    session: Session = Depends(get_db),
) -> dict:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Authentication required")
    try:
        claims = decode_access_token(credentials.credentials)
    except (AuthenticationError, RuntimeError):
        raise HTTPException(status_code=401, detail="Invalid or expired access token")

    revoked = session.get(RevokedToken, claims["jti"])
    if revoked is not None:
        raise HTTPException(status_code=401, detail="Access token has been revoked")

    user = session.get(User, claims["sub"])
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="User is inactive or unavailable")
    return claims


def get_current_principal(
    claims: dict = Depends(get_current_token_claims),
    session: Session = Depends(get_db),
) -> Principal:
    user = session.get(User, claims["sub"])
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="User is inactive or unavailable")

    memberships = session.execute(
        select(ProjectMembership.project_id, ProjectMembership.role)
        .join(Project, Project.id == ProjectMembership.project_id)
        .where(
            ProjectMembership.user_id == user.id,
            Project.enabled.is_(True),
        )
    ).all()
    project_roles = {}
    for project_id, role_value in memberships:
        try:
            project_roles[project_id] = Role(role_value)
        except ValueError:
            continue

    return Principal(
        user_id=user.id,
        project_roles=project_roles,
        active=user.is_active,
        platform_owner=user.is_platform_owner,
    )
