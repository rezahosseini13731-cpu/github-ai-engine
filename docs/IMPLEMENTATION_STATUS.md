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
- Cloudflare GLM-4.7-Flash plan generation with untrusted task-data framing, strict JSON/schema parsing, and no tool access.
- Planner prompt/completion token counts and conservative model-specific cost estimates are recorded against task budgets before a plan can be submitted.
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
- In-flight model/agent usage is still accounted for if the task is cancelled while a request is running; cancellation remains terminal.
- OpenHands SDK/OpenCode desk evaluation with pinned candidate versions; neither runtime is selected for production.

## Validation status

- Full CI run #208 passed on commit `c989ef9d38c522a4666526f2ebe85e21244cef27`: **123 tests passed**, one Starlette/HTTPX deprecation warning; compile step included `scripts/`.
- Runtime candidate smoke run #40 passed on the same commit: pinned OpenHands SDK install/import and OpenCode CLI/SDK install/import. This is not a coding-task benchmark.
- The optional Cloudflare live-smoke job was correctly skipped on ordinary PR synchronization; it requires the explicit label and repository secrets.
- Cloudflare provider behavior is covered by mocked response, usage, cost, and malformed-response tests. A label-triggered live-provider job is integrated into the existing CI workflow but has not yet been run with real credentials.
- In-flight planner/agent usage remains recorded if the Owner cancels a task during a request; the task stays cancelled.
- Earlier focused handoff/orchestrator/agent-run tests recorded 29 passes on an earlier commit.
- Migration tests use SQLite and Alembic autogenerate checks. No live PostgreSQL instance or concurrency/backup-restore validation has been performed.
- Sandbox tests use mocked Docker/HTTP. No real container execution, adversarial isolation test, GitHub App installation, or OpenHands/OpenCode coding task has been performed.

## Not production-ready

- User invitation/creation, password reset, MFA enrollment/rotation, recovery-code reissue, and IP/network rate limiting.
- Full audit integration into login/logout and all sensitive operations, plus external integrity checkpoints.
- Full specialist handoff orchestration, real Developer/QA/Security LLM execution, and independent artifact-verification gates.
- Live Cloudflare model call using repository secrets; the manual workflow requires Owner setup of least-privilege secrets.
- Live GitHub App installation, webhook delivery/replay persistence, repository checkout/inspection, branch creation, and approved PR operations.
- Fair synthetic OpenHands/OpenCode coding benchmark using the same model/provider and isolated workspaces.
- Real sandbox execution, hardened VM/microVM isolation, storage quotas, and adversarial isolation/egress tests.
- Live PostgreSQL migration, row-locking/concurrency, and backup/restore validation.

## Current policy

No real project repository or customer/property data is connected. No untrusted code is executed. Agent merge and deployment are denied by policy. The pull request remains open and unmerged.
