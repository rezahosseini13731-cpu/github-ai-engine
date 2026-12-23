"""Run the offline task planner locally; this script never executes tasks."""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from enum import StrEnum

from app.offline_core import TaskAction, TaskRequest, plan_task


DEMO_TASKS = (
    ("Compare client lists", "Compare two supplied client lists and report duplicates."),
    ("Run regression tests", "Run pytest and report coverage against acceptance criteria."),
    ("Add property search", "Implement a search feature in the property form screen."),
    ("Review access controls", "Review authentication permissions and report security gaps."),
    ("Update project guide", "Update the README documentation with local setup steps."),
    ("Investigate urgent outage", "Investigate the critical service outage and summarize impact."),
    ("Merge approved change", "Merge the reviewed pull request after checks pass.", TaskAction.MERGE),
    ("Unclear request", "Please take a look at this when you can."),
)


def _json_value(value: object) -> object:
    if isinstance(value, StrEnum):
        return value.value
    if isinstance(value, tuple):
        return [_json_value(item) for item in value]
    if isinstance(value, dict):
        return {key: _json_value(item) for key, item in value.items()}
    return value


def build_report(request: TaskRequest) -> dict[str, object]:
    plan = plan_task(request)
    report = asdict(plan)
    report["execution_allowed"] = False
    report["notice"] = (
        "Planning only. No task was executed, no files or services were accessed, "
        "and approval_required=False is not execution permission."
    )
    return _json_value(report)  # type: ignore[return-value]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Classify and route a task offline. Does not execute it."
    )
    parser.add_argument("--demo", action="store_true", help="run built-in synthetic scenarios")
    parser.add_argument("--title", help="task title")
    parser.add_argument("--description", help="task description")
    parser.add_argument(
        "--action",
        choices=[action.value for action in TaskAction],
        default=TaskAction.ANALYZE.value,
        help="declared action type (default: analyze)",
    )
    return parser


def main() -> int:
    args = _parser().parse_args()
    if args.demo:
        if args.title or args.description:
            raise SystemExit("--demo cannot be combined with --title or --description")
        for item in DEMO_TASKS:
            title, description = item[0], item[1]
            action = item[2] if len(item) == 3 else TaskAction.ANALYZE
            print(json.dumps(
                {"input": {"title": title, "description": description, "action": action.value},
                 "plan": build_report(TaskRequest(title, description, action))},
                ensure_ascii=False,
            ))
        return 0

    if not args.title or not args.description:
        raise SystemExit("provide --title and --description, or use --demo")
    request = TaskRequest(args.title, args.description, TaskAction(args.action))
    print(json.dumps(build_report(request), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
