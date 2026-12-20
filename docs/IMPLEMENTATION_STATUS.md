# Implementation status

## Implemented in the security-control-plane draft

- FastAPI health endpoint and provider abstraction.
- Cloudflare Workers AI adapter for development-only model calls.
- Argon2 password hashing and verification.
- Short-lived signed access-token issue/verification helpers with role and project-scope validation.
- TOTP verification implemented with Python standard-library primitives; one-time recovery codes are stored as password hashes.
- Role and project-scope policy decisions.
- Explicit agent hard-deny for merge and deployment.
- Expiring Owner approval requests bound to exact canonical payload, project, action, and verified Owner/project identity.
- In-memory tamper-evident audit hash-chain with canonical immutable event snapshots.
- In-memory project registry constrained by an explicit repository allowlist.
- Specialist capability profiles for Project Manager, Developer, QA, and Security.
- CI workflow with SHA-pinned GitHub Actions.

## Validation status

- Local verification mirror built from the fetched feature-branch source: 24 tests passed.
- RFC 6238 TOTP known test vector checked successfully.
- GitHub Actions CI bootstrap on develop completed successfully.
- The feature-branch GitHub Actions run has not yet returned a run record; do not interpret the develop bootstrap run as a test of this feature branch.

## Not production-ready

The following are intentionally not claimed as complete:
- Persistent identity, memberships, projects, tasks, approvals, and audit storage.
- Authentication routes/middleware, enrollment, lockout, revocation, and rate limiting.
- Transactional one-time approval execution and durable audit integrity checkpoints.
- GitHub App installation, webhook signature verification, or repository operations.
- Sandbox lifecycle, isolation policy, and runtime engine selection.
- Operational agent orchestration or PR creation.

## Current policy

No real project repository or customer data is connected. No untrusted code is executed. Merge and deployment are denied to agents.
