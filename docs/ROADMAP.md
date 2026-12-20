# Roadmap

## Phase 0 — repository foundation
- [x] Private standalone repository
- [x] main and develop branches
- [x] Minimal FastAPI application
- [x] Pluggable provider contract
- [x] Cloudflare development adapter
- [ ] CI, linting, type checking, dependency and secret scanning

## Phase 1 — security and control plane
- [x] Password hashing, short-lived JWT, TOTP and recovery-code primitives
- [x] Role and project-scoped authorization policy
- [x] Owner-approval request primitive bound to exact payload
- [x] Tamper-evident in-memory audit-chain prototype
- [x] Specialist role capability profiles
- [ ] Persistent user, project, task, approval, and audit stores
- [ ] Authentication middleware, enrollment, revocation, lockout and rate limiting
- [ ] Durable one-time approvals, expiry, and verified Owner identity
- [ ] Database migrations, transaction tests, and backup/restore validation

## Phase 2 — project and task orchestration
- [ ] Multi-project registry with explicit GitHub repository allowlist
- [ ] Task lifecycle, structured plans, budgets, cancellation and resumability
- [ ] Agent handoff contracts and independent QA/Security gates
- [ ] Provider response validation, token/cost limits, retries and telemetry

## Phase 3 — GitHub integration
- [ ] GitHub App registration and least-privilege permissions
- [ ] Read-only repository inspection first
- [ ] Branch and PR preparation behind explicit Owner approvals
- [ ] No agent merge or deployment capability

## Phase 4 — execution engine and sandbox
- [ ] Evaluate OpenHands SDK and OpenCode in a separate test harness
- [ ] Select runtime adapter based on reproducible tests
- [ ] Disposable per-task isolation; network, filesystem, CPU, memory and time restrictions
- [ ] Adversarial sandbox and secret-exposure tests

## Phase 5 — controlled pilot
- [ ] Synthetic-only test project
- [ ] CI, regression, threat-model and failure-mode validation
- [ ] Human review of every proposed change
- [ ] HOSSEINI considered only after independent validation and explicit connection approval

## Non-goals until separately approved
- Production deployment or server purchase
- Connecting HOSSEINI or any real customer repository
- Automatic merge, release, or deployment
