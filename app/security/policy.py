from dataclasses import dataclass

from app.security.roles import Action, Role


@dataclass(frozen=True)
class Principal:
    user_id: str
    role: Role
    project_ids: frozenset[str]
    active: bool = True


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    requires_owner_approval: bool
    reason: str


_ROLE_ACTIONS: dict[Role, frozenset[Action]] = {
    Role.OWNER: frozenset(Action),
    Role.PROJECT_MANAGER: frozenset({
        Action.VIEW_PROJECT, Action.PLAN_TASK, Action.READ_AUDIT,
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


def authorize(principal: Principal, project_id: str, action: Action) -> PolicyDecision:
    if not principal.active or not principal.user_id:
        return PolicyDecision(False, False, "principal_inactive")
    if not isinstance(principal.role, Role):
        return PolicyDecision(False, False, "invalid_role")
    if not project_id or project_id not in principal.project_ids:
        return PolicyDecision(False, False, "project_scope_denied")
    if action in _ALWAYS_DENIED_TO_AGENT:
        return PolicyDecision(False, False, "action_disabled_by_system_policy")
    if action not in _ROLE_ACTIONS[principal.role]:
        return PolicyDecision(False, False, "role_permission_denied")
    needs_approval = action in _OWNER_APPROVAL_REQUIRED and principal.role != Role.OWNER
    reason = "allowed_pending_owner_approval" if needs_approval else "allowed"
    return PolicyDecision(True, needs_approval, reason)
