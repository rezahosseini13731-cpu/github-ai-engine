# Roadmap

## Phase 0 — repository foundation
- [x] Private standalone repository
- [x] main and develop branches
- [x] Minimal FastAPI application
- [x] Pluggable provider contract
- [x] Cloudflare development adapter
- [x] SHA-pinned Python CI workflow

## Phase 1 — security and persistence
- [x] Argon2 password hashing, short-lived JWT, TOTP and one-time recovery-code primitives
- [x] Project-specific role and project-scope authorization
- [x] Encrypted storage helper for MFA secrets
- [x] Database-backed password + MFA login service and account lockout
- [x] Single platform Owner bootstrap with one-time TOTP and recovery-code display
- [x] Login, current-user and logout endpoints with token revocation
- [x] Expiring Owner approval primitive bound to exact payload, project, action and Owner membership
- [x] Persistent approval lifecycle with one-time, requester-bound consumption
- [x] Persistent audit-chain append and verification with database row locking
- [x] SQLAlchemy schema for users, projects, memberships, tasks, approvals, audit, agent runs and revoked tokens
- [x] Initial Alembic migration and SQLite migration tests
- [ ] Password reset, MFA enrollment/rotation and recovery-code reissue
- [ ] IP/network rate limiting and abuse monitoring
- [ ] User invitation/creation and staff onboarding
- [ ] Integrate audit append into all security-sensitive operations and add external integrity checkpoints
- [ ] Live PostgreSQL migration, concurrency, backup and restore tests

## Phase 2 — project and task orchestration
- [x] Database-backed project registration/list/detail endpoints
- [x] Explicit repository allowlist enforcement for project registration
- [x] Platform Owner project-membership assignment
- [x] Task state machine with approval-gated execution and terminal states
- [x] Project-scoped task create/list/cancel endpoints
- [x] Token and cost budget enforcement with fail-closed overrun
- [x] Project Owner approval inbox and decision endpoints
- [x] Provider-independent runtime adapter contract and explicit registry
- [x] Strict task-plan schema, dependency DAG validation, per-step budget ceilings, and versioned plan persistence
- [x] Exact-payload Owner approval and plan revision/rejection lifecycle
- [x] Persistent specialist agent-run lifecycle and immutable handoff binding
- [x] Model-generated plans through Cloudflare GLM with strict schema validation
- [x] Planner token/cost telemetry and task-budget accounting
- [ ] Plan resumability and end-to-end agent-run lifecycle orchestration
- [x] Agent handoff/output contracts and deterministic role-routing validation
- [ ] Independent QA/Security gates with artifact verification
- [x] Planner provider response validation and token/cost telemetry
- [ ] Retry policy, provider failover, and specialist-agent usage orchestration

## Phase 3 — GitHub integration
- [x] RS256 GitHub App JWT helper and scoped read-only installation-token broker
- [x] Webhook signature verification helper
- [ ] Create and install GitHub App with least-privilege permissions
- [ ] Read-only repository inspection and webhook delivery/replay handling
- [ ] Branch and PR preparation behind explicit Owner approvals
- [ ] No agent merge or deployment capability

## Phase 4 — execution engine and sandbox
- [x] Desk review of OpenHands SDK and OpenCode with version-pinned evaluation targets
- [x] Docker sandbox prototype with fail-closed network/filesystem/resource controls
- [x] Install and smoke-test pinned OpenHands SDK and OpenCode versions in isolated CI
- [ ] Head-to-head synthetic coding benchmark using identical prompts and acceptance tests
- [ ] Real Docker/rootless execution and adversarial escape/egress tests
- [ ] Select runtime adapter based on reproducible results
- [ ] Production-grade VM/microVM or equivalent isolation and workspace storage quotas

## Phase 5 — controlled pilot
- [ ] Synthetic-only test project
- [ ] CI, regression, threat-model and failure-mode validation
- [ ] Human review of every proposed change
- [ ] HOSSEINI considered only after independent validation and explicit connection approval

## Non-goals until separately approved
- Production deployment or server purchase
- Connecting HOSSEINI or any real customer repository
- Automatic merge, release, or deployment
