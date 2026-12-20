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
- OpenHands SDK/OpenCode desk evaluation with pinned candidate versions; no engine selected.

## Validation status

- Local verification mirror of fetched feature-branch source: **72 tests passed**.
- Alembic migration applied to SQLite test database; metadata check found no schema drift.
- Login/MFA, recovery-code consumption, account lockout, logout/revocation, bootstrap, project-role/allowlist boundaries, approval API/lifecycle, task state machine/API/budgets, audit-chain, GitHub App helper, runtime registry, and sandbox-policy/cleanup tests passed against local SQLite/mocked Docker/HTTP.
- RFC 6238 TOTP known test vector passed.
- GitHub Actions feature-branch CI run #166 (50693612294) passed: compileall succeeded and 72 tests passed, 1 warning. Job 156426273895; tested head commit e60959d6b29e243e4adb0c0c62fb5f27df0c03ea.
- No live PostgreSQL instance, GitHub App installation, OpenHands/OpenCode run, or real Docker sandbox execution has been configured or tested.

## Not production-ready

- User invitation/creation, password reset, MFA enrollment/rotation, and IP/network rate limiting.
- Audit integration into login/logout and all remaining sensitive actions, plus external integrity checkpoints.
- GitHub App installation, webhook delivery/replay persistence, and repository inspection/PR operations.
- Task planning/orchestration and specialist agent execution.
- Real sandbox execution, hardened VM/microVM isolation, and runtime engine selection.

## Current policy

No real project repository or customer data is connected. No untrusted code is executed. Agent merge and deployment are denied by policy.
