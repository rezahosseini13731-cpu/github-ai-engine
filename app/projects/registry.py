from dataclasses import dataclass
import re


_REPOSITORY_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


@dataclass(frozen=True)
class Project:
    project_id: str
    repository_full_name: str
    default_branch: str = "main"
    enabled: bool = True


class ProjectRegistry:
    """In-memory allowlist registry. Replace with a durable store before deployment."""

    def __init__(self, allowed_repositories: set[str]) -> None:
        self._allowed = {name.lower() for name in allowed_repositories}
        self._projects: dict[str, Project] = {}

    def register(self, project: Project) -> None:
        if not project.project_id or not _REPOSITORY_PATTERN.fullmatch(
            project.repository_full_name
        ):
            raise ValueError("Invalid project identifier or GitHub repository name")
        canonical_repo = project.repository_full_name.lower()
        if canonical_repo not in self._allowed:
            raise PermissionError("Repository is not on the configured allowlist")
        if project.project_id in self._projects:
            raise ValueError("Project identifier already exists")
        if any(
            item.repository_full_name.lower() == canonical_repo
            for item in self._projects.values()
        ):
            raise ValueError("Repository is already registered")
        self._projects[project.project_id] = Project(
            project_id=project.project_id,
            repository_full_name=project.repository_full_name,
            default_branch=project.default_branch,
            enabled=project.enabled,
        )

    def get(self, project_id: str) -> Project:
        project = self._projects.get(project_id)
        if project is None or not project.enabled:
            raise LookupError("Project not found or disabled")
        return project

    def list_enabled(self) -> tuple[Project, ...]:
        return tuple(project for project in self._projects.values() if project.enabled)
