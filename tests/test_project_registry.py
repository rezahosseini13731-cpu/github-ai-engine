import pytest

from app.projects.registry import Project, ProjectRegistry


def test_registry_accepts_only_allowlisted_repositories() -> None:
    registry = ProjectRegistry({"org/repo-a"})
    registry.register(Project("project-a", "org/repo-a"))
    assert registry.get("project-a").repository_full_name == "org/repo-a"


def test_registry_rejects_non_allowlisted_repository() -> None:
    registry = ProjectRegistry({"org/repo-a"})
    with pytest.raises(PermissionError):
        registry.register(Project("project-b", "org/repo-b"))


def test_registry_rejects_duplicate_repository() -> None:
    registry = ProjectRegistry({"org/repo-a"})
    registry.register(Project("project-a", "org/repo-a"))
    with pytest.raises(ValueError, match="already registered"):
        registry.register(Project("project-b", "ORG/REPO-A"))


def test_disabled_project_is_not_accessible() -> None:
    registry = ProjectRegistry({"org/repo-a"})
    registry.register(Project("project-a", "org/repo-a", enabled=False))
    with pytest.raises(LookupError):
        registry.get("project-a")
