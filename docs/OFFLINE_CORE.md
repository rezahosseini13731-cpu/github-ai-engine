# Offline task-planning core

This module is a deterministic, dependency-free rules engine. It does not call an LLM,
network service, GitHub, a filesystem, a database, or a sandbox.

## Current capabilities

- Validate bounded task title and description inputs.
- Classify common task types using explicit English and Persian keyword rules.
- Route tasks to Security, QA, Developer, or Project Manager.
- Assign a deterministic priority only when explicit priority/urgency terms are present.
- Identify missing task context using simple, visible rules.
- Mark file writes, external side effects, merge, deploy, deletion, database migrations,
  and sensitive operations as requiring Owner approval. Text that implies file or code changes
  (for example, implement, edit, modify, update, or write) is conservatively flagged. Direct
  external actions such as sending, publishing, uploading, executing commands, installing,
  granting access, transferring funds, or restarting services are also flagged in English
  and Persian. Whole-word matching reduces accidental matches inside unrelated words.
- Return a structured plan with reasons that can be inspected and tested.

## Important limitations

This is not semantic understanding and it does not execute or dispatch tasks. Keyword
matching can still misclassify ambiguous wording and cannot reliably infer intent from
natural language. Whole-word matching reduces substring false positives but does not
eliminate false negatives. A missing keyword match falls back to Project Manager triage
rather than guessing. The approval result is a planning signal,
not an authorization token or enforcement boundary. No endpoint exposes this module
yet; it is currently a Python library for trusted in-process use and tests.

## Example

    from app.offline_core import TaskRequest, plan_task

    plan = plan_task(
        TaskRequest(
            title="Review authentication",
            description="Check permissions and report security gaps.",
        )
    )
    print(plan.assigned_role)
    print(plan.approval_required)
    print(plan.rationale)

All consequential operations must remain blocked until a separate authenticated approval
and execution layer is implemented. Never interpret approval_required=False as permission
to modify files, call external services, merge, deploy, or access real customer data.


## Local scenario runner

From the repository root, install the project in editable mode and run the synthetic
scenario set:

    python -m pip install -e ".[dev]"
    python scripts/offline_task_demo.py --demo

To classify a single task without executing it:

    python scripts/offline_task_demo.py --title "Compare client lists" --description "Compare two supplied lists and report differences."

The command prints JSON with the proposed category, role, priority, rationale, missing
information, approval flags, and an explicit `execution_allowed: false`. It performs
no network requests and reads or writes no task files. Scenarios are synthetic examples;
they are not real customer or property records.

The scenario tests are part of the standard pytest suite. Keyword rules are deliberately
simple, so their outputs should be treated as triage suggestions and reviewed by a human.
