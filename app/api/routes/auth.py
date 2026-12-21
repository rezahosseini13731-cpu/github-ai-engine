from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_principal, get_current_token_claims, get_db
from app.db.models import RevokedToken
from app.security.auth import AuthenticationError
from app.security.auth_service import authenticate
from app.security.policy import Principal


router = APIRouter(prefix="/auth", tags=["authentication"])


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=1024)
    totp_code: str | None = Field(default=None, min_length=6, max_length=6)
    recovery_code: str | None = Field(default=None, min_length=8, max_length=128)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = 600


class CurrentUserResponse(BaseModel):
    user_id: str
    project_roles: dict[str, str]
    platform_owner: bool


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, session: Session = Depends(get_db)) -> LoginResponse:
    try:
        token = authenticate(
            session,
            username=payload.username,
            password=payload.password,
            totp_code=payload.totp_code,
            recovery_code=payload.recovery_code,
        )
    except AuthenticationError as exc:
        status_code = 423 if "locked" in str(exc).lower() else 401
        raise HTTPException(status_code=status_code, detail=str(exc))
    except RuntimeError:
        raise HTTPException(status_code=503, detail="Authentication service is not configured")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return LoginResponse(access_token=token)


@router.get("/me", response_model=CurrentUserResponse)
def current_user(principal: Principal = Depends(get_current_principal)) -> CurrentUserResponse:
    return CurrentUserResponse(
        user_id=principal.user_id,
        project_roles={key: value.value for key, value in principal.project_roles.items()},
        platform_owner=principal.platform_owner,
    )


@router.post("/logout")
def logout(
    claims: dict = Depends(get_current_token_claims),
    session: Session = Depends(get_db),
) -> dict[str, bool]:
    expires_at = datetime.fromtimestamp(claims["exp"], tz=timezone.utc)
    session.add(
        RevokedToken(
            jti=claims["jti"],
            expires_at=expires_at,
            revoked_at=datetime.now(timezone.utc),
        )
    )
    session.commit()
    return {"revoked": True}
