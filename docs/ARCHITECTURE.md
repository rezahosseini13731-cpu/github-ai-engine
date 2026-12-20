# Architecture

## Intended system

```text
Platform Owner
   | bootstrap + MFA login + short-lived revocable JWT
   v
FastAPI control plane
   |-- Identity, MFA, project-specific role resolution
   |-- PostgreSQL: users, memberships, projects, tasks, approvals, audit, runs
   |-- Project registry + repository allowlist
   |-- Task state machine, budgets, cancellation and approval gates
   |-- Specialist agents: PM / Developer / QA / Security
   |-- Provider interface (Cloudflare GLM-4.7-Flash for development)
   |-- GitHub App adapter (least privilege, read-only first)
   |-- Persistent approval service + hash-chained audit trail
   |
   | signed, scoped, short-lived job request
   v
Isolated disposable job runner (separate host / VM boundary)
   |-- one project + one task per workspace
   |-- restricted network, filesystem, CPU, memory, time
   |-- OpenHands or OpenCode runtime adapter (decision pending)
   |-- tests, static analysis, security checks
   v
Proposed patch -> Owner-reviewed Pull Request
   |
   +--> merge and deployment are outside agent authority
```

## Trust boundaries

- The FastAPI control plane must not execute untrusted project code.
- Each job runner is isolated, disposable, resource-limited, and scoped to one task and repository.
- Model output, repository files, issues, pull-request text, and dependency metadata are untrusted input.
- Structured model output must be schema-validated and checked against deterministic policy before any side effect.
- GitHub credentials are short-lived where possible and scoped to explicitly registered repositories.
- Initial GitHub App tokens are restricted to the registered repository list and read-only permissions.
- Write operations and PR creation require an Owner approval decision bound to the exact payload.
- Agent merge and deployment actions are denied regardless of agent role.
- Project membership and role are explicit per project; a role in one project grants no authority in another.
- Platform Owner authority is distinct from project Owner membership and is limited to platform administration plus project access.
- Task execution is gated by an explicit state machine; token/cost budget overruns stop the task.

## Current implementation boundary

The repository contains FastAPI health/authentication/project/task/approval routes, first platform Owner bootstrap, bearer-token validation/revocation, project-specific role resolution, password + MFA login with lockout, encrypted MFA secret storage, project registration constrained by an environment allowlist, task state machine and budget enforcement, project Owner approval inbox/decision, persistent approval lifecycle, persistent audit-chain append/verification, SQLAlchemy models, and an initial Alembic migration.

The GitHub App is not installed or connected; no repository read/write operation has been executed. User invitation/creation, password reset, MFA enrollment/rotation, rate limiting, full audit integration, task planning/orchestration, specialist agent execution, repository inspection, sandbox execution, and end-to-end PR creation remain incomplete. PostgreSQL connectivity and row-lock concurrency have not been validated against a live server.

## Design decisions

- Multi-project by design; HOSSEINI is only a future pilot project.
- Project roles are assigned per membership, not globally.
- A single platform Owner bootstraps the system; project Owners remain separate memberships.
- PostgreSQL is the target durable database; SQLite is used only for local tests.
- GitHub App integration starts read-only and repository-scoped.
- Keep model providers replaceable.
- Keep the control plane separate from the execution runtime.
- Evaluate OpenHands SDK and OpenCode behind a common runtime interface before selecting either.
- No automatic PR merge or deployment.
