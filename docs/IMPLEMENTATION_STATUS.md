# Implementation status

## Implemented in the current draft

- FastAPI health endpoint and provider abstraction.
- Cloudflare Workers AI adapter for development-only model calls.
- Argon2 password hashing and short-lived JWTs with project-specific role claims.
- TOTP verification, one-time recovery codes, and Fernet encryption helper for MFA secrets.
- Database-backed password + MFA login service with five-failure, 15-minute account lockout.
- Project-specific role authorization and explicit hard-deny for agent merge/deployment.
- Expiring Owner approval primitives bound to exact payload, project, action, and Owner membership.
- In-memory tamper-evident audit-chain prototype.
- Explicit in-memory project allowlist registry.
- SQLAlchemy models and initial Alembic migration for users, projects, memberships, tasks, approvals, audit and agent runs.
- Four specialist agent capability profiles.
- SHA-pinned GitHub Actions CI workflow and local environment template.

## Validation status

- Local verification mirror of the fetched feature-branch source: **34 tests passed**.
- Alembic migration applied successfully to SQLite test database.
- Alembic metadata check: no schema drift.
- RFC 6238 TOTP known test vector passed.
- Database-backed login, recovery-code consumption and lockout tests passed against SQLite.
- GitHub Actions bootstrap CI on develop passed; the feature-branch workflow still has no run record. The develop bootstrap run is not counted as feature-branch validation.
- No live PostgreSQL instance has been configured or tested.

## Not production-ready

- Authentication HTTP routes/middleware, first-Owner bootstrap, token revocation, password reset, MFA enrollment/rotation and IP-based rate limiting.
- Durable approval transition/consumption service.
- Persistent audit append service with PostgreSQL row locking and external integrity checkpoints.
- Database-backed project registry and project/membership administration.
- GitHub App installation, webhook signature verification, repository checkout and PR operations.
- Sandbox lifecycle, isolation policy and runtime engine selection.
- End-to-end task orchestration and specialist agent execution.

## Current policy

No real project repository or customer data is connected. No untrusted code is executed. Agent merge and deployment are denied by policy.
