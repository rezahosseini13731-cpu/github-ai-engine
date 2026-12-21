# Implementation status

## Implemented in the current draft

- FastAPI health, login, current-user, logout, project, task, and approval routes.
- One-time platform Owner bootstrap; a partial unique index prevents a second platform Owner.
- Argon2 password hashing, short-lived JWTs with project-specific roles, and database-backed token revocation.
- TOTP verification, one-time recovery codes, and Fernet encryption for MFA secrets.
- Database-backed password + MFA login service with five-failure, 15-minute account lockout.
- Project-specific authorization, separate platform Owner scope, and hard-deny for agent merge/deployment.
- SQLAlchemy schema and initial Alembic migration for users, projects, memberships, tasks, approvals, audit, agent runs, and revoked tokens.
- Project registration restricted by the environment repository allowlist; platform Owner-only membership assignment.
- Task state machine with approval-gated execution, project-scoped task create/list/cancel APIs, token/cost budgets, and fail-closed budget enforcement.
- Project Owner approval inbox/decision API; approval create/decision/consume events are appended to the persistent audit chain.
- Persistent audit-chain append and verification using a locked chain-head row.
- Read-only GitHub App token broker with RS256 app JWT, repository allowlist enforcement, and permission response validation.
- GitHub webhook HMAC-SHA256 signature verification helper.
- Provider-independent runtime contract and explicit runtime registry.
- Docker sandbox prototype with digest-pinned image, non-root user, no network, read-only root filesystem, dropped capabilities, no-new-privileges, CPU/memory/PID/time limits, bounded logs, and mandatory cleanup.
- Specialist-agent role profiles and strict Pydantic handoff/output contracts.
- Deterministic orchestration validation gates bind each handoff/output to task, project, step, context digest, assigned role, and token/cost budgets. Persistent agent-run lifecycle now records provider/model, immutable handoff digest, usage, completion status, and audit events. Runs require an enabled project, a running task that has passed Owner approval, the expected sender role, and remaining task budget. These are lifecycle/validation primitives only; they do not call a model or execute code.
- OpenHands SDK/OpenCode desk evaluation with pinned candidate versions; no engine selected.

## Validation status

- Earlier full-suite CI run #172 passed on commit `bf04b378075dcf1d0ec337d017aee379253a0595`; all CI steps completed successfully.
- Runtime candidate smoke run #4 passed on that same commit: OpenHands SDK installation/import and OpenCode CLI/SDK installation/import succeeded. This is a package/API smoke test, not an agent task benchmark.
- New focused handoff/orchestrator/agent-run tests: **29 passed** in a local isolated test harness using the fetched branch source. The migration test now asserts the persisted handoff digest column.
- The latest branch head is `7d4f14f583fece4f183dfe8684b676de59b30472`. No GitHub Actions run was returned for the latest changes, so the updated full suite and migration have not yet passed repository CI.
- Earlier verification on commit `e60959d6b29e243e4adb0c0c62fb5f27df0c03ea` recorded 72 tests passed, 1 warning.
- Alembic migration was applied to a SQLite test database; metadata check found no schema drift.
- RFC 6238 TOTP known test vector passed.
- Sandbox tests use mocked Docker/HTTP. No live PostgreSQL instance, GitHub App installation, OpenHands/OpenCode task execution, or real Docker sandbox execution has been configured or tested.

## Not production-ready

- User invitation/creation, password reset, MFA enrollment/rotation, and IP/network rate limiting.
- Audit integration into login/logout and all remaining sensitive actions, plus external integrity checkpoints.
- GitHub App installation, webhook delivery/replay persistence, repository inspection, branch creation, and approved PR operations.
- Persistent task planner, real specialist-agent LLM invocation, QA/Security independent gates, and end-to-end handoff orchestration.
- Fair synthetic OpenHands/OpenCode task benchmark using the same model/provider and isolated workspaces.
- Real sandbox execution, hardened VM/microVM isolation, storage quotas, and adversarial isolation/egress tests.
- Live PostgreSQL migration, row-locking/concurrency, and backup/restore validation.

## Current policy

No real project repository or customer data is connected. No untrusted code is executed. Agent merge and deployment are denied by policy. The pull request remains open and unmerged.
