from dataclasses import dataclass

from app.security.roles import Role


@dataclass(frozen=True)
class AgentProfile:
    role: Role
    objective: str
    allowed_capabilities: tuple[str, ...]
    prohibited_capabilities: tuple[str, ...]


AGENT_PROFILES = {
    Role.PROJECT_MANAGER: AgentProfile(
        Role.PROJECT_MANAGER,
        "Clarify scope, split work, track dependencies, and prepare plans.",
        ("read_project", "draft_plan", "assign_specialist"),
        ("execute_code", "push_changes", "merge_pull_request", "deploy"),
    ),
    Role.DEVELOPER: AgentProfile(
        Role.DEVELOPER,
        "Implement approved changes in an isolated task workspace.",
        ("read_task", "edit_workspace", "run_limited_commands", "propose_patch"),
        ("approve_own_work", "merge_pull_request", "deploy"),
    ),
    Role.QA: AgentProfile(
        Role.QA,
        "Design and run permitted tests; report reproducible findings.",
        ("read_workspace", "run_tests", "report_findings"),
        ("change_production_code", "merge_pull_request", "deploy"),
    ),
    Role.SECURITY: AgentProfile(
        Role.SECURITY,
        "Review dependencies, permissions, secrets exposure, and attack surface.",
        ("read_workspace", "inspect_dependencies", "report_findings"),
        ("exfiltrate_secrets", "merge_pull_request", "deploy"),
    ),
}
