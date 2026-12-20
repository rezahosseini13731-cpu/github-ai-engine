from app.security.policy import Principal, authorize, authorize_platform
from app.security.roles import Action, Role


def test_developer_code_change_requires_owner_approval() -> None:
    principal = Principal("dev-1", {"project-a": Role.DEVELOPER})
    decision = authorize(principal, "project-a", Action.PROPOSE_CODE_CHANGE)
    assert decision.allowed is True
    assert decision.requires_owner_approval is True


def test_developer_can_request_pr_only_with_owner_approval() -> None:
    principal = Principal("dev-1", {"project-a": Role.DEVELOPER})
    decision = authorize(principal, "project-a", Action.CREATE_PULL_REQUEST)
    assert decision.allowed is True
    assert decision.requires_owner_approval is True


def test_roles_are_project_specific() -> None:
    principal = Principal("user-1", {
        "project-a": Role.PROJECT_MANAGER,
        "project-b": Role.DEVELOPER,
    })
    assert authorize(principal, "project-a", Action.PLAN_TASK).allowed
    assert not authorize(principal, "project-a", Action.PROPOSE_CODE_CHANGE).allowed
    assert authorize(principal, "project-b", Action.PROPOSE_CODE_CHANGE).requires_owner_approval


def test_project_scope_is_enforced() -> None:
    principal = Principal("dev-1", {"project-a": Role.DEVELOPER})
    assert not authorize(principal, "project-b", Action.VIEW_PROJECT).allowed


def test_merge_and_deploy_are_always_denied_to_agent() -> None:
    owner = Principal("owner-1", {"project-a": Role.OWNER})
    assert not authorize(owner, "project-a", Action.MERGE_PULL_REQUEST).allowed
    assert not authorize(owner, "project-a", Action.DEPLOY).allowed


def test_inactive_principal_is_denied() -> None:
    principal = Principal("dev-1", {"project-a": Role.DEVELOPER}, active=False)
    assert not authorize(principal, "project-a", Action.VIEW_PROJECT).allowed


def test_platform_owner_has_platform_management_scope() -> None:
    principal = Principal("platform-owner", {}, platform_owner=True)
    assert authorize_platform(principal, Action.MANAGE_PROJECTS).allowed
    assert authorize(principal, "new-project", Action.VIEW_PROJECT).allowed
    assert not authorize(principal, "new-project", Action.MERGE_PULL_REQUEST).allowed


def test_project_owner_is_not_automatically_platform_owner() -> None:
    principal = Principal("owner-1", {"project-a": Role.OWNER})
    assert not authorize_platform(principal, Action.MANAGE_PROJECTS).allowed


def test_project_owner_cannot_manage_platform_users_or_projects() -> None:
    principal = Principal("owner-1", {"project-a": Role.OWNER})
    assert not authorize(principal, "project-a", Action.MANAGE_PROJECTS).allowed
    assert not authorize(principal, "project-a", Action.MANAGE_USERS).allowed
