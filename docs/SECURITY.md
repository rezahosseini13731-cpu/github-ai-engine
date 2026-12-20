# Security baseline

## Implemented primitives (not yet production authentication)

- Argon2 password hashing and verification helpers.
- Short-lived HS256 access-token helpers that fail closed without a 32-byte JWT secret.
- TOTP verification and hashed one-time recovery-code helpers.
- Role-based, project-scoped authorization decisions.
- Explicit hard-deny policy for agent merge and deployment actions.
- Owner approval requests bound to a SHA-256 digest of the exact proposed payload.
- In-memory tamper-evident audit hash-chain primitive.
- Specialist role capability profiles for Project Manager, Developer, QA, and Security.

These are domain/security primitives only. They are not yet wired into HTTP authentication middleware, a user store, a durable approval store, or a persistent audit database.

## Required before any deployment

- Add secure user enrollment, password reset, account lockout/rate limits, session revocation, TOTP enrollment confirmation, and recovery-code rotation.
- Persist users, project memberships, approval states, and audit events in a database with migrations and transaction boundaries.
- Restrict approval decisions to authenticated Owner identities; bind approvals to a one-time action execution and enforce expiry.
- Store audit events append-only with independent integrity checkpoints; a hash chain alone does not prevent a privileged database operator from rewriting the entire chain.
- Never commit API tokens, GitHub App private keys, installation tokens, or customer data.
- Load secrets from a secret manager or environment injection; do not log them.
- Do not expose unauthenticated task, repository, or execution endpoints.
- Do not execute generated shell commands or code on the API/control-plane host.
- Treat repository contents, issues, pull-request text, and model output as untrusted.
- Use an explicit per-project allowlist and least-privilege GitHub App permissions.
- Require human approval for writes and external side effects. Agent merge and deployment remain disabled by policy.
- Apply network egress restrictions, CPU/memory/time limits, filesystem isolation, and cleanup to job runners.
- Redact credentials and sensitive payloads from errors and logs.

**This repository is not deployable yet.** No operational GitHub connection, sandbox, or production authentication flow is enabled.
