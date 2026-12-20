# Roadmap

## Phase 0 — repository foundation
- [x] Private standalone repository
- [x] main and develop branches
- [x] Minimal FastAPI application
- [x] Pluggable provider contract
- [x] Cloudflare development adapter
- [ ] CI, linting, type checking, dependency and secret scanning

## Phase 1 — safe control plane
- [ ] Configuration and typed settings
- [ ] Authentication and role-based authorization
- [ ] Project registry with explicit repository allowlist
- [ ] Task lifecycle and structured agent plans
- [ ] Approval gates and append-only audit events
- [ ] Provider response validation and token/cost limits

## Phase 2 — GitHub integration
- [ ] GitHub App registration and least-privilege permissions
- [ ] Read-only repository inspection first
- [ ] Branch and PR preparation behind explicit approvals
- [ ] No automatic merge or deployment

## Phase 3 — isolated execution
- [ ] Evaluate OpenHands SDK and OpenCode in a separate test harness
- [ ] Select disposable sandbox architecture
- [ ] Network, filesystem, CPU, memory, and time restrictions
- [ ] Test collection and security review

## Phase 4 — controlled pilot
- [ ] Synthetic-only test project
- [ ] Adversarial and failure-mode tests
- [ ] Human review of every proposed change
- [ ] HOSSEINI considered only after independent validation and explicit connection approval
