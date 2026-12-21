# Security baseline

## Implemented in this development branch

- Argon2 password hashing and verification.
- Short-lived signed access tokens with project-specific role claims and database-backed token revocation.
- TOTP verification, hashed one-time recovery codes, and Fernet authenticated encryption for stored MFA secrets.
- One-time initial platform Owner bootstrap; the database enforces at most one platform Owner.
- Database-backed password + MFA login service with a five-failure, 15-minute account lockout.
- Bearer-token authentication dependencies and login, current-user, and logout API routes.
- Project-specific role authorization; platform administration is restricted to the platform Owner.
- Explicit hard-deny rules for agent merge and deployment.
- SQLAlchemy relational models and initial Alembic migration for users, projects, memberships, tasks, approvals, audit chain, agent runs, and revoked tokens.
- Platform Owner project registration, project-scoped listing/details, and membership assignment; repository registration is constrained by an explicit environment allowlist.
- Task state machine, project-scoped task create/list/cancel routes, token/cost budgets, and fail-closed budget enforcement.
- Cloudflare GLM planning endpoint that has no tool access, treats task content as untrusted data, validates strict JSON and dependency graphs, records token/cost usage, and persists the exact plan digest.
- Owner approval is bound to the stored plan revision and digest; rejected plans return to planning, and approved plans cannot be consumed against altered content.
- In-flight model and agent usage is recorded even when an Owner cancels the task while a request is active.
- Project Owner approval inbox and decision routes; approval creation, decision, and one-time consumption are persistently audited.
- Persistent audit-chain append and verification service using a locked audit-chain-head row.
- GitHub App RS256 JWT creation, read-only installation-token scoping to registered repositories, and webhook HMAC-SHA256 signature verification. No app is installed or connected yet.
- Provider-independent runtime contract and explicit runtime registry; no engine is selected by default.
- Docker sandbox prototype with digest-pinned image requirement, non-root container user, network disabled, read-only root filesystem, dropped capabilities, no-new-privileges, resource limits, bounded logs, and mandatory cleanup.

## Required before any deployment

- Add secure user invitation/creation, password reset, MFA enrollment/rotation and recovery-code reissue flows.
- Add IP/network rate limiting and operational abuse monitoring beyond per-account lockout.
- Integrate audit append into login/logout, all security-sensitive operations, and operational workflows; restrict database update/delete permissions on audit tables.
- Add independent audit integrity checkpoints outside the primary database.
- Verify migrations, row-lock concurrency, and backup/restore against a live PostgreSQL instance.
- Run the label-gated Cloudflare provider smoke using least-privilege repository secrets; no live model call has been made yet.
- Configure a real GitHub App with only the required read-only permissions for the first integration test.
- Run the sandbox on a separate host using rootless Docker or a stronger VM/microVM boundary; perform real adversarial escape and egress tests.
- Build and pin a reviewed sandbox image by digest; enforce workspace storage quotas.
- Add secrets management, TLS termination, security headers, request-size limits, and operational monitoring.

## Non-negotiable controls

- Never commit API tokens, GitHub App private keys, installation tokens, JWT secrets, encryption keys, or customer data.
- Never log passwords, MFA codes, recovery codes, access tokens, or decrypted secrets.
- Do not expose unauthenticated task, repository, or execution endpoints.
- Do not execute generated shell commands or code on the API/control-plane host.
- Treat repository contents, issues, pull-request text, task descriptions, and model output as untrusted.
- Planning model output is data only: no tools or code execution are exposed to the planner, and every plan requires schema validation and Owner approval.
- Use an explicit per-project repository allowlist and least-privilege GitHub App permissions.
- Require Owner approval for writes and external side effects. Agent merge and deployment remain disabled.
- Apply network egress restrictions, CPU/memory/time limits, filesystem isolation, and cleanup to job runners.

**This repository is not deployable yet.** No operational GitHub connection, sandbox image, Docker execution host, or live PostgreSQL database is configured.
