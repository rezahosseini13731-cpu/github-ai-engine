import pytest

from app.offline_core import AgentRole, Priority, TaskAction, TaskCategory, TaskRequest, plan_task


def test_security_task_routes_to_security_and_flags_sensitive_operation() -> None:
    plan = plan_task(TaskRequest("Review security", "Review authentication and rotate secret credentials safely."))
    assert plan.category == TaskCategory.SECURITY_REVIEW
    assert plan.assigned_role == AgentRole.SECURITY
    assert plan.approval_required is True
    assert plan.approval_reasons


def test_test_task_routes_to_qa() -> None:
    plan = plan_task(TaskRequest("Run tests", "Run pytest and inspect regression failures."))
    assert plan.category == TaskCategory.TESTING
    assert plan.assigned_role == AgentRole.QA


def test_code_task_routes_to_developer_and_reports_missing_target() -> None:
    plan = plan_task(TaskRequest("Implement search", "Implement a new search feature."))
    assert plan.category == TaskCategory.CODE_CHANGE
    assert plan.assigned_role == AgentRole.DEVELOPER
    assert "target file, module, or screen" in plan.missing_information


def test_planning_task_routes_to_project_manager() -> None:
    plan = plan_task(TaskRequest("Prioritize roadmap", "Prioritize the next roadmap items."))
    assert plan.category == TaskCategory.PLANNING
    assert plan.assigned_role == AgentRole.PROJECT_MANAGER


def test_analysis_task_is_not_approval_gated_by_default() -> None:
    plan = plan_task(TaskRequest("Compare lists", "Compare these two lists and report differences."))
    assert plan.category == TaskCategory.ANALYSIS
    assert plan.approval_required is False


@pytest.mark.parametrize(
    ("action", "expected"),
    [
        (TaskAction.WRITE_FILES, True),
        (TaskAction.EXTERNAL_SIDE_EFFECT, True),
        (TaskAction.MERGE, True),
        (TaskAction.DEPLOY, True),
        (TaskAction.DELETE_DATA, True),
        (TaskAction.DATABASE_MIGRATION, True),
        (TaskAction.READ, False),
        (TaskAction.ANALYZE, False),
    ],
)
def test_action_policy(action: TaskAction, expected: bool) -> None:
    plan = plan_task(TaskRequest("Routine task", "Review the supplied information.", action))
    assert plan.approval_required is expected


def test_sensitive_terms_trigger_approval_even_for_analysis() -> None:
    plan = plan_task(TaskRequest("Check release plan", "Analyze the production deployment plan."))
    assert plan.approval_required is True


def test_urgent_priority_is_explicit_and_deterministic() -> None:
    plan = plan_task(TaskRequest("Critical outage", "Investigate a production outage."))
    assert plan.priority == Priority.URGENT


@pytest.mark.parametrize(("title", "description"), [
    ("", "some description"), ("title", ""), (" ", "description"),
])
def test_empty_input_is_rejected(title: str, description: str) -> None:
    with pytest.raises(ValueError):
        TaskRequest(title, description)


def test_unknown_task_falls_back_to_project_manager_for_triage() -> None:
    plan = plan_task(TaskRequest("Miscellaneous", "Please handle this unusual request."))
    assert plan.category == TaskCategory.GENERAL
    assert plan.assigned_role == AgentRole.PROJECT_MANAGER
    assert any("no specialist rule" in item for item in plan.rationale)


@pytest.mark.parametrize("title, description", [
    ("Edit property form", "Modify the property form validation logic."),
    ("Update project guide", "Update the README documentation with local setup steps."),
    ("Implement property search", "Add a new search feature in the property screen."),
    ("ویرایش فایل", "تغییر فایل تنظیمات و ذخیره نسخه جدید."),
])
def test_text_that_implies_file_or_code_changes_requires_owner_approval(title, description):
    plan = plan_task(TaskRequest(title, description))
    assert plan.approval_required is True


def test_approval_keyword_matching_does_not_match_inside_unrelated_words():
    plan = plan_task(TaskRequest("Review credit information", "Analyze the client credit profile and summarize it."))
    assert plan.approval_required is False


@pytest.mark.parametrize("title, description", [
    ("Send customer email", "Send the customer an appointment confirmation."),
    ("Publish release notes", "Publish the approved notes to the public site."),
    ("Run a script", "Execute the maintenance script on the service."),
    ("Grant access", "Grant access to the external contractor account."),
    ("Upload report", "Upload the report to the shared portal."),
    ("Transfer funds", "Transfer funds to the nominated account."),
    ("Restart service", "Restart the production service."),
    ("ارسال پیام", "ارسال پیام اطلاع‌رسانی برای مشتری."),
    ("اجرای دستور", "اجرای دستور روی سرویس عملیاتی."),
    ("تغییر مجوز", "اعطای دسترسی به حساب کاربری."),
])
def test_external_side_effects_require_owner_approval(title, description):
    plan = plan_task(TaskRequest(title, description))
    assert plan.approval_required is True


@pytest.mark.parametrize("title, description", [
    ("Draft an email", "Prepare a draft email for owner review without sending it."),
    ("Review delivery logs", "Analyze the latest email delivery logs and report errors."),
])
def test_describing_or_drafting_external_actions_does_not_alone_trigger_approval(title, description):
    plan = plan_task(TaskRequest(title, description))
    assert plan.approval_required is False


def test_whole_word_matching_avoids_latest_becoming_a_test_task():
    plan = plan_task(TaskRequest("Review latest metrics", "Summarize the latest service metrics."))
    assert plan.category == TaskCategory.GENERAL


def test_priority_matching_avoids_negated_or_embedded_terms():
    plan = plan_task(TaskRequest("Noncritical update", "This is an unimportant, noncritical note."))
    assert plan.priority == Priority.NORMAL


def test_profile_does_not_count_as_a_target_file():
    plan = plan_task(TaskRequest("Implement profile search", "Implement search in the profile service."))
    assert "target file, module, or screen" in plan.missing_information
