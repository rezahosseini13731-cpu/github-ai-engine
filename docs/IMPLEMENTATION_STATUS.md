# Implementation status

## Implemented in the security-control-plane draft

- FastAPI health endpoint and provider abstraction.
- Cloudflare Workers AI adapter for development-only model calls.
- Argon2 password hashing and verification.
- Short-lived signed access-token issue/verification helpers.
- TOTP verification and hashed one-time recovery-code helpers.
- Role and project-scope policy decisions.
- Explicit agent hard-deny for merge and deployment.
- Approval requests bound to a canonical payload digest.
- In-memory audit hash-chain with integrity verification.
- In-memory project registry constrained by an explicit repository allowlist.
- Specialist capability profiles for Project Manager, Developer, QA, and Security.
- CI workflow with SHA-pinned GitHub Actions.

## Not production-ready

The following are intentionally not claimed as complete:
- Persistent identity, memberships, projects, tasks, approvals, and audit storage.
- Authentication routes/middleware, enrollment, lockout, revocation, and rate limiting.
- Verified Owner identity in the approval service and transactional one-time execution.
- GitHub App installation, webhook signature verification, or repository operations.
- Sandbox lifecycle, isolation policy, and runtime engine selection.
- Operational agent orchestration, PR creation, merge, or deployment.

## Current policy

No real project repository or customer data is connected. No untrusted code is executed. Merge and deployment are denied to agents.
