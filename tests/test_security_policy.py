from app.security.policy import Principal, authorize
from app.security.roles import Action, Role


def test_developer_code_change_requires_owner_approval() -> None:
    principal = Principal("dev-1", Role.DEVELOPER, frozenset({"project-a"}))
    decision = authorize(principal, "project-a", Action.PROPOSE_CODE_CHANGE)
    assert decision.allowed is True
    assert decision.requires_owner_approval is True


def test_developer_can_request_pr_only_with_owner_approval() -> None:
    principal = Principal("dev-1", Role.DEVELOPER, frozenset({"project-a"}))
    decision = authorize(principal, "project-a", Action.CREATE_PULL_REQUEST)
    assert decision.allowed is True
    assert decision.requires_owner_approval is True


def test_project_scope_is_enforced() -> None:
    principal = Principal("dev-1", Role.DEVELOPER, frozenset({"project-a"}))
    assert not authorize(principal, "project-b", Action.VIEW_PROJECT).allowed


def test_merge_and_deploy_are_always_denied_to_agent() -> None:
    owner = Principal("owner-1", Role.OWNER, frozenset({"project-a"}))
    assert not authorize(owner, "project-a", Action.MERGE_PULL_REQUEST).allowed
    assert not authorize(owner, "project-a", Action.DEPLOY).allowed


def test_inactive_principal_is_denied() -> None:
    principal = Principal("dev-1", Role.DEVELOPER, frozenset({"project-a"}), active=False)
    assert not authorize(principal, "project-a", Action.VIEW_PROJECT).allowed
