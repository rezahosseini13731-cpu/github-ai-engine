from dataclasses import dataclass

from app.security.roles import Action, Role


@dataclass(frozen=True)
class Principal:
    user_id: str
    project_roles: dict[str, Role]
    active: bool = True
    platform_owner: bool = False


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    requires_owner_approval: bool
    reason: str


_ROLE_ACTIONS: dict[Role, frozenset[Action]] = {
    Role.OWNER: frozenset(Action) - frozenset({Action.MANAGE_PROJECTS, Action.MANAGE_USERS}),
    Role.PROJECT_MANAGER: frozenset({
        Action.VIEW_PROJECT, Action.PLAN_TASK, Action.CANCEL_TASK, Action.READ_AUDIT,
    }),
    Role.DEVELOPER: frozenset({
        Action.VIEW_PROJECT, Action.PROPOSE_CODE_CHANGE, Action.CREATE_PULL_REQUEST,
        Action.RUN_TESTS,
    }),
    Role.QA: frozenset({
        Action.VIEW_PROJECT, Action.RUN_TESTS,
    }),
    Role.SECURITY: frozenset({
        Action.VIEW_PROJECT, Action.REVIEW_SECURITY, Action.READ_AUDIT,
    }),
}

_ALWAYS_DENIED_TO_AGENT = frozenset({
    Action.MERGE_PULL_REQUEST,
    Action.DEPLOY,
})
_OWNER_APPROVAL_REQUIRED = frozenset({
    Action.PROPOSE_CODE_CHANGE,
    Action.CREATE_PULL_REQUEST,
    Action.MANAGE_PROJECTS,
    Action.MANAGE_USERS,
})
_PLATFORM_ACTIONS = frozenset({
    Action.MANAGE_PROJECTS,
    Action.MANAGE_USERS,
    Action.READ_AUDIT,
})


def authorize(principal: Principal, project_id: str, action: Action) -> PolicyDecision:
    if not principal.active or not principal.user_id:
        return PolicyDecision(False, False, "principal_inactive")
    if not project_id:
        return PolicyDecision(False, False, "project_scope_denied")
    role = Role.OWNER if principal.platform_owner else principal.project_roles.get(project_id)
    if role is None:
        return PolicyDecision(False, False, "project_scope_denied")
    if not isinstance(role, Role):
        return PolicyDecision(False, False, "invalid_role")
    if action in _ALWAYS_DENIED_TO_AGENT:
        return PolicyDecision(False, False, "action_disabled_by_system_policy")
    if action not in _ROLE_ACTIONS[role]:
        return PolicyDecision(False, False, "role_permission_denied")
    needs_approval = action in _OWNER_APPROVAL_REQUIRED and role != Role.OWNER
    reason = "allowed_pending_owner_approval" if needs_approval else "allowed"
    return PolicyDecision(True, needs_approval, reason)


def authorize_platform(principal: Principal, action: Action) -> PolicyDecision:
    if not principal.active or not principal.user_id:
        return PolicyDecision(False, False, "principal_inactive")
    if not principal.platform_owner:
        return PolicyDecision(False, False, "platform_owner_required")
    if action not in _PLATFORM_ACTIONS:
        return PolicyDecision(False, False, "platform_action_not_allowed")
    return PolicyDecision(True, False, "allowed")
