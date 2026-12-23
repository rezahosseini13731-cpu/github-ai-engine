import json
import subprocess
import sys
from pathlib import Path

import pytest

from app.offline_core import AgentRole, Priority, TaskAction, TaskCategory, TaskRequest, plan_task
from scripts.offline_task_demo import DEMO_TASKS, build_report


@pytest.mark.parametrize(
    ("title", "description", "action", "category", "role", "approval"),
    [
        ("Compare client lists", "Compare two supplied client lists and report duplicates.",
         TaskAction.ANALYZE, TaskCategory.ANALYSIS, AgentRole.PROJECT_MANAGER, False),
        ("Run regression tests", "Run pytest and report coverage against acceptance criteria.",
         TaskAction.ANALYZE, TaskCategory.TESTING, AgentRole.QA, False),
        ("Add property search", "Implement a search feature in the property form screen.",
         TaskAction.ANALYZE, TaskCategory.CODE_CHANGE, AgentRole.DEVELOPER, False),
        ("Review access controls", "Review authentication permissions and report security gaps.",
         TaskAction.ANALYZE, TaskCategory.SECURITY_REVIEW, AgentRole.SECURITY, False),
        ("Update project guide", "Update the README documentation with local setup steps.",
         TaskAction.ANALYZE, TaskCategory.DOCUMENTATION, AgentRole.PROJECT_MANAGER, False),
        ("Investigate urgent outage", "Investigate the critical service outage and summarize impact.",
         TaskAction.ANALYZE, TaskCategory.GENERAL, AgentRole.PROJECT_MANAGER, False),
        ("Merge approved change", "Merge the reviewed pull request after checks pass.",
         TaskAction.MERGE, TaskCategory.GENERAL, AgentRole.PROJECT_MANAGER, True),
        ("Unclear request", "Please take a look at this when you can.",
         TaskAction.ANALYZE, TaskCategory.GENERAL, AgentRole.PROJECT_MANAGER, False),
    ],
)
def test_non_sensitive_scenario_matrix(title, description, action, category, role, approval):
    plan = plan_task(TaskRequest(title, description, action))
    assert plan.category == category
    assert plan.assigned_role == role
    assert plan.approval_required is approval


def test_demo_report_never_claims_execution_permission():
    report = build_report(TaskRequest("Routine review", "Compare the supplied notes."))
    assert report["execution_allowed"] is False
    assert "not execution permission" in report["notice"]


def test_demo_contains_expected_synthetic_scenarios():
    assert len(DEMO_TASKS) == 8


def test_cli_demo_emits_eight_json_lines():
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, "scripts/offline_task_demo.py", "--demo"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )
    rows = [json.loads(line) for line in result.stdout.splitlines()]
    assert len(rows) == 8
    assert all(row["plan"]["execution_allowed"] is False for row in rows)


def test_cli_requires_title_and_description():
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, "scripts/offline_task_demo.py"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "provide --title and --description" in result.stderr
