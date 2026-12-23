from dataclasses import dataclass
from enum import StrEnum


class TaskCategory(StrEnum):
    SECURITY_REVIEW = "security_review"
    TESTING = "testing"
    CODE_CHANGE = "code_change"
    PLANNING = "planning"
    DOCUMENTATION = "documentation"
    ANALYSIS = "analysis"
    GENERAL = "general"


class AgentRole(StrEnum):
    SECURITY = "security"
    QA = "qa"
    DEVELOPER = "developer"
    PROJECT_MANAGER = "project_manager"


class Priority(StrEnum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class TaskAction(StrEnum):
    ANALYZE = "analyze"
    READ = "read"
    WRITE_FILES = "write_files"
    EXTERNAL_SIDE_EFFECT = "external_side_effect"
    MERGE = "merge"
    DEPLOY = "deploy"
    DELETE_DATA = "delete_data"
    DATABASE_MIGRATION = "database_migration"


@dataclass(frozen=True, slots=True)
class TaskRequest:
    title: str
    description: str
    action: TaskAction = TaskAction.ANALYZE

    def __post_init__(self) -> None:
        if not isinstance(self.title, str) or not self.title.strip():
            raise ValueError("title must be a non-empty string")
        if not isinstance(self.description, str) or not self.description.strip():
            raise ValueError("description must be a non-empty string")
        if len(self.title) > 200:
            raise ValueError("title must be at most 200 characters")
        if len(self.description) > 10_000:
            raise ValueError("description must be at most 10000 characters")
        if not isinstance(self.action, TaskAction):
            raise ValueError("action must be a TaskAction value")


@dataclass(frozen=True, slots=True)
class TaskPlan:
    category: TaskCategory
    assigned_role: AgentRole
    priority: Priority
    approval_required: bool
    approval_reasons: tuple[str, ...]
    missing_information: tuple[str, ...]
    rationale: tuple[str, ...]
    planner_version: str = "offline-rules-1"
