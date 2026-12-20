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
- Four specialist agent capability profiles, Cloudflare development provider adapter, SHA-pinned CI workflow, and local environment template.

## Validation status

- Local verification mirror of fetched feature-branch source: **65 tests passed**.
- Alembic migration applied to SQLite test database; metadata check found no schema drift.
- Login/MFA, recovery-code consumption, account lockout, logout/revocation, bootstrap, project-role/allowlist boundaries, approval API/lifecycle, task state machine/API/budgets, audit-chain, and GitHub App helper tests passed against local SQLite/mocked HTTP.
- RFC 6238 TOTP known test vector passed.
- GitHub Actions bootstrap workflow on develop passed; feature-branch workflow has not returned a run record, so that develop run is not counted as feature-branch validation.
- No live PostgreSQL instance or GitHub App installation has been configured or tested.

## Not production-ready

- User invitation/creation, password reset, MFA enrollment/rotation, and IP/network rate limiting.
- Audit integration into login/logout and all remaining sensitive actions, plus external integrity checkpoints.
- GitHub App installation, webhook delivery/replay persistence, and repository inspection/PR operations.
- Task planning/orchestration, specialist agent execution, sandbox lifecycle, and runtime engine selection.

## Current policy

No real project repository or customer data is connected. No untrusted code is executed. Agent merge and deployment are denied by policy.
