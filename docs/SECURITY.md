# Security baseline

## Implemented in this development branch

- Argon2 password hashing and verification.
- Short-lived signed access tokens with project-specific role claims.
- TOTP verification using standard-library primitives and hashed one-time recovery codes.
- Fernet authenticated encryption for stored MFA secrets; the encryption key is injected through the environment.
- Database-backed password + MFA login service with a five-failure, 15-minute account lockout.
- Project-specific role authorization and explicit hard-deny rules for agent merge and deployment.
- Owner approval primitives bound to exact canonical payload, project, action, expiry, and an active Owner membership for that project.
- SQLAlchemy relational models and an initial Alembic migration for users, projects, memberships, tasks, approvals, audit chain, and agent runs.
- In-memory audit-chain verification and a durable audit schema foundation.

## Required before any deployment

- Add authentication routes and bearer-token middleware, token revocation, rate limiting, password reset, MFA enrollment/rotation, and recovery-code reissue.
- Add a secure first-Owner bootstrap CLI or one-time setup flow.
- Persist approval transitions with transactional one-time consumption.
- Implement audit append using a locked audit-chain-head row, independent integrity checkpoints, and database permissions that prevent update/delete.
- Add project/membership CRUD endpoints with repository allowlisting and project-scoped authorization.
- Verify the Alembic migration against a live PostgreSQL instance and test backup/restore.
- Add secrets management, security headers, request-size limits, and operational monitoring.

## Non-negotiable controls

- Never commit API tokens, GitHub App private keys, installation tokens, JWT secrets, encryption keys, or customer data.
- Never log passwords, MFA codes, recovery codes, access tokens, or decrypted secrets.
- Do not expose unauthenticated task, repository, or execution endpoints.
- Do not execute generated shell commands or code on the API/control-plane host.
- Treat repository contents, issues, pull-request text, and model output as untrusted.
- Use an explicit per-project repository allowlist and least-privilege GitHub App permissions.
- Require Owner approval for writes and external side effects. Agent merge and deployment remain disabled.
- Apply network egress restrictions, CPU/memory/time limits, filesystem isolation, and cleanup to job runners.

**This repository is not deployable yet.** No operational GitHub connection, sandbox, or production database is configured.
