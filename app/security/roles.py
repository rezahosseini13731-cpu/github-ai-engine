from enum import StrEnum


class Role(StrEnum):
    OWNER = "owner"
    PROJECT_MANAGER = "project_manager"
    DEVELOPER = "developer"
    QA = "qa"
    SECURITY = "security"


class Action(StrEnum):
    VIEW_PROJECT = "view_project"
    PLAN_TASK = "plan_task"
    CANCEL_TASK = "cancel_task"
    PROPOSE_CODE_CHANGE = "propose_code_change"
    RUN_TESTS = "run_tests"
    REVIEW_SECURITY = "review_security"
    CREATE_PULL_REQUEST = "create_pull_request"
    APPROVE_ACTION = "approve_action"
    MANAGE_PROJECTS = "manage_projects"
    MANAGE_USERS = "manage_users"
    READ_AUDIT = "read_audit"
    MERGE_PULL_REQUEST = "merge_pull_request"
    DEPLOY = "deploy"
