from decimal import Decimal
import re
from pathlib import PurePosixPath

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.security.roles import Role


_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_ALLOWED_HANDOFFS = {
    Role.PROJECT_MANAGER: frozenset({Role.DEVELOPER, Role.QA, Role.SECURITY}),
    Role.DEVELOPER: frozenset({Role.QA}),
    Role.QA: frozenset({Role.DEVELOPER, Role.SECURITY}),
    Role.SECURITY: frozenset({Role.DEVELOPER}),
}


def _validate_workspace_path(value: str) -> str:
    if not value or "\x00" in value or "\\" in value:
        raise ValueError("Artifact paths must be normalized relative POSIX paths")
    path = PurePosixPath(value)
    parts = value.split("/")
    if path.is_absolute() or any(part in {"", ".", ".."} or ":" in part for part in parts):
        raise ValueError("Artifact paths must remain inside the task workspace")
    return value


class AgentHandoff(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    task_id: str = Field(min_length=1, max_length=64)
    project_id: str = Field(min_length=1, max_length=64)
    from_role: Role
    to_role: Role
    step_id: str = Field(min_length=1, max_length=64)
    instructions: str = Field(min_length=1, max_length=12000)
    acceptance_criteria: tuple[str, ...] = Field(min_length=1, max_length=20)
    context_sha256: str
    max_tokens: int = Field(gt=0, le=2_000_000)
    max_cost_usd: Decimal = Field(gt=0, max_digits=10, decimal_places=4)

    @field_validator("context_sha256")
    @classmethod
    def validate_context_digest(cls, value: str) -> str:
        if not _SHA256.fullmatch(value):
            raise ValueError("Context digest must be a lowercase SHA-256 hex digest")
        return value

    @model_validator(mode="after")
    def validate_handoff(self):
        allowed = _ALLOWED_HANDOFFS.get(self.from_role, frozenset())
        if self.to_role not in allowed:
            raise ValueError("Agent handoff is not allowed for this role")
        return self


class AgentFinding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    severity: str = Field(pattern="^(info|low|medium|high|critical)$")
    code: str = Field(min_length=1, max_length=80)
    message: str = Field(min_length=1, max_length=4000)
    path: str | None = None

    @field_validator("path")
    @classmethod
    def validate_path(cls, value: str | None) -> str | None:
        return _validate_workspace_path(value) if value is not None else None


class AgentOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    task_id: str = Field(min_length=1, max_length=64)
    project_id: str = Field(min_length=1, max_length=64)
    step_id: str = Field(min_length=1, max_length=64)
    context_sha256: str
    role: Role
    status: str = Field(pattern="^(succeeded|blocked|failed)$")
    summary: str = Field(min_length=1, max_length=4000)
    changed_paths: tuple[str, ...] = Field(default=(), max_length=200)
    findings: tuple[AgentFinding, ...] = Field(default=(), max_length=100)
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    cost_usd: Decimal = Field(default=Decimal("0"), ge=0, max_digits=10, decimal_places=6)
    next_role: Role | None = None

    @field_validator("context_sha256")
    @classmethod
    def validate_context_digest(cls, value: str) -> str:
        if not _SHA256.fullmatch(value):
            raise ValueError("Context digest must be a lowercase SHA-256 hex digest")
        return value

    @field_validator("changed_paths")
    @classmethod
    def validate_changed_paths(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(_validate_workspace_path(value) for value in values)

    @model_validator(mode="after")
    def validate_next_role(self):
        if self.role not in _ALLOWED_HANDOFFS:
            raise ValueError("Only specialist agent roles may emit agent output")
        if self.next_role is not None:
            allowed = _ALLOWED_HANDOFFS.get(self.role, frozenset())
            if self.next_role not in allowed:
                raise ValueError("Agent requested an unauthorized handoff")
            if self.status != "succeeded":
                raise ValueError("Blocked or failed agents cannot request a handoff")
        return self
