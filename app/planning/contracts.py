"""Strict, bounded task-plan contracts; no tools or execution instructions."""
from decimal import Decimal
import re

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.security.roles import Role


_STEP_ID = re.compile(r"^[a-z][a-z0-9_-]{0,47}$")
_PLAN_ROLES = frozenset({Role.DEVELOPER, Role.QA, Role.SECURITY})


class PlanStep(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    step_id: str = Field(min_length=1, max_length=48)
    title: str = Field(min_length=1, max_length=160)
    assigned_role: Role
    instructions: str = Field(min_length=1, max_length=6000)
    acceptance_criteria: tuple[str, ...] = Field(min_length=1, max_length=12)
    depends_on: tuple[str, ...] = Field(default=(), max_length=20)
    max_tokens: int = Field(gt=0, le=2_000_000)
    max_cost_usd: Decimal = Field(gt=0, max_digits=10, decimal_places=4)

    @model_validator(mode="after")
    def validate_role_and_id(self):
        if not _STEP_ID.fullmatch(self.step_id):
            raise ValueError("Step ID must be a lowercase slug")
        if self.assigned_role not in _PLAN_ROLES:
            raise ValueError("Plan steps may only target Developer, QA, or Security")
        if self.step_id in self.depends_on:
            raise ValueError("A plan step cannot depend on itself")
        if len(set(self.depends_on)) != len(self.depends_on):
            raise ValueError("Duplicate step dependencies are not allowed")
        return self


class TaskPlanProposal(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    title: str = Field(min_length=1, max_length=200)
    objective: str = Field(min_length=1, max_length=4000)
    acceptance_criteria: tuple[str, ...] = Field(min_length=1, max_length=20)
    steps: tuple[PlanStep, ...] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def validate_dependency_graph(self):
        by_id = {step.step_id: step for step in self.steps}
        if len(by_id) != len(self.steps):
            raise ValueError("Plan step IDs must be unique")
        for step in self.steps:
            missing = set(step.depends_on) - set(by_id)
            if missing:
                raise ValueError("Plan step references an unknown dependency")

        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(step_id: str) -> None:
            if step_id in visiting:
                raise ValueError("Plan dependencies must be acyclic")
            if step_id in visited:
                return
            visiting.add(step_id)
            for dependency in by_id[step_id].depends_on:
                visit(dependency)
            visiting.remove(step_id)
            visited.add(step_id)

        for step_id in by_id:
            visit(step_id)
        return self
