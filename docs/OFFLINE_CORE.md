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
  and sensitive operations as requiring Owner approval.
- Return a structured plan with reasons that can be inspected and tested.

## Important limitations

This is not semantic understanding and it does not execute or dispatch tasks. Keyword
matching can misclassify ambiguous wording. A missing keyword match falls back to
Project Manager triage rather than guessing. The approval result is a planning signal,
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
