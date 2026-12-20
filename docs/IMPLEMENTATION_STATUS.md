# Implementation status

## Implemented in the current draft

- FastAPI health endpoint and replaceable provider interface.
- Cloudflare GLM-4.7-Flash adapter for development-only model calls.
- Argon2 password hashing and short-lived JWTs with project-specific role claims.
- TOTP verification, one-time recovery codes, and Fernet encryption for MFA secrets.
- Database-backed password + MFA login service with five-failure, 15-minute account lockout.
- Project-specific role authorization and hard-deny rules for agent merge/deployment.
- Expiring Owner approval primitives bound to exact payload, project, action, and Owner membership.
- SQLAlchemy schema and initial Alembic migration for users, projects, memberships, tasks, approvals, audit and agent runs.
- Persistent approval lifecycle with active Owner membership checks, expiry, requester binding, exact payload/action/project binding, and one-time consumption.
- Persistent audit-chain append and verification using a locked chain-head row.
- Four specialist agent capability profiles.
- SHA-pinned GitHub Actions workflow and local environment template.

## Validation status

- Local verification mirror of fetched feature-branch source: **39 tests passed**.
- Alembic migration applied to SQLite test database.
- Alembic metadata check found no schema drift.
- Database-backed login, recovery-code consumption, lockout, persistent approval and audit-chain tests passed against SQLite.
- RFC 6238 TOTP known test vector passed.
- GitHub Actions bootstrap workflow on develop passed; feature-branch workflow has not returned a run record, so that develop run is not counted as feature-branch validation.
- No live PostgreSQL instance has been configured or tested.

## Not production-ready

- Authentication HTTP routes/middleware, first-Owner bootstrap, token revocation, password reset, MFA enrollment/rotation and IP-based rate limiting.
- Database-backed project/membership administration and repository allowlist enforcement at API boundaries.
- Audit integration into every sensitive action and external integrity checkpoints.
- GitHub App installation, webhook signature verification, repository checkout and PR operations.
- Sandbox lifecycle, isolation policy and runtime engine selection.
- End-to-end task orchestration and specialist agent execution.

## Current policy

No real project repository or customer data is connected. No untrusted code is executed. Agent merge and deployment are denied by policy.
