# Implementation status

## Implemented in the current draft

- FastAPI health, authentication, project, task, approval, and task-plan routes.
- One-time platform Owner bootstrap; a partial unique index prevents a second platform Owner.
- Argon2 password hashing, short-lived JWTs with project-specific roles, and database-backed token revocation.
- TOTP verification, one-time recovery codes, and Fernet encryption for stored MFA secrets.
- Database-backed password + MFA login with five-failure, 15-minute account lockout.
- Project-scoped authorization, separate platform Owner scope, and hard-deny for agent merge/deployment.
- SQLAlchemy schema and Alembic migration for users, projects, memberships, tasks, versioned task plans, approvals, audit, agent runs, and revoked tokens.
- Project registration restricted by an environment repository allowlist; platform Owner-only membership assignment.
- Task state machine with approval-gated execution, project-scoped task create/list/cancel APIs, token/cost budgets, and fail-closed overrun.
- Project Owner approval inbox/decision API; approval create/decision/consume events are appended to the persistent audit chain.
- Validated task-plan contract: bounded plan size, allowed specialist roles, unique step IDs, dependency existence, acyclic dependency graph, and per-step token/cost ceilings.
- Persistent task-plan revisions with canonical JSON SHA-256, exact-payload Owner approval, approval/rejection handling, and safe return to planning after a rejected plan.
- Approved-plan consumption is bound to the exact plan revision and digest before the task can transition to approved.
- Persistent audit-chain append and verification using a locked chain-head row.
- Read-only GitHub App token broker with RS256 app JWT, repository allowlist enforcement, and permission response validation.
- GitHub webhook HMAC-SHA256 signature verification helper.
- Provider-independent runtime contract and explicit runtime registry.
- Docker sandbox prototype with digest-pinned image, non-root user, no network, read-only root filesystem, dropped capabilities, no-new-privileges, resource limits, bounded logs, and mandatory cleanup.
- Specialist-agent roles and strict Pydantic handoff/output contracts.
- Deterministic routing and validation gates bind handoffs/outputs to task, project, step, context digest, role, and token/cost budgets.
- Persistent agent-run lifecycle records provider/model, immutable handoff digest, usage, completion status, and audit events. Runs require an enabled project, Owner-approved running task, expected sender role, and remaining task budget.
- OpenHands SDK/OpenCode desk evaluation with pinned candidate versions; neither runtime is selected for production.

## Validation status

- Full CI run #189 passed on commit `4468a6a3e6410b8e5112535db21512e1a0381129`.
- Runtime candidate smoke run #21 passed on the same commit: OpenHands SDK install/import and OpenCode CLI/SDK install/import. This is a package/API smoke test, not an agent task benchmark.
- Earlier full CI run #172 passed on commit `bf04b378075dcf1d0ec337d017aee379253a0595`; earlier runtime smoke run #4 also passed on that commit.
- Earlier focused handoff/orchestrator/agent-run tests recorded 29 passes in an isolated test harness.
- New task-planning, plan-approval, and migration changes are on the latest branch head `188865e88859d1742221720fbc53e8dc8cfe7696`. No CI run has yet been returned for this latest head; do not treat the planner changes as CI-verified yet.
- Migration tests use SQLite and Alembic autogenerate checks. No live PostgreSQL instance or concurrency/backup-restore validation has been performed.
- Sandbox tests use mocked Docker/HTTP. No real container execution, adversarial isolation test, GitHub App installation, or OpenHands/OpenCode coding task has been performed.

## Not production-ready

- User invitation/creation, password reset, MFA enrollment/rotation, recovery-code reissue, and IP/network rate limiting.
- Full audit integration into login/logout and all sensitive operations, plus external integrity checkpoints.
- Model-generated task planning; the current API validates and stores a structured plan proposal but does not yet call Cloudflare.
- Full plan resumption and end-to-end specialist handoff execution.
- Independent QA/Security gates that inspect real workspace artifacts and test evidence.
- Live GitHub App installation, webhook delivery/replay persistence, repository checkout/inspection, branch creation, and approved PR operations.
- Fair synthetic OpenHands/OpenCode coding benchmark using the same model/provider and isolated workspaces.
- Real sandbox execution, hardened VM/microVM isolation, storage quotas, and adversarial isolation/egress tests.
- Live PostgreSQL migration, row-locking/concurrency, and backup/restore validation.

## Current policy

No real project repository or customer/property data is connected. No untrusted code is executed. Agent merge and deployment are denied by policy. The pull request remains open and unmerged.
