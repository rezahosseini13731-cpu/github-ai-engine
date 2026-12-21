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
- [x] Create synthetic benchmark fixture and independent acceptance evaluator
- [x] Prepare separate OpenHands SDK and OpenCode candidate images
- [x] Implement disposable-VM, no-network candidate containers and restricted model broker
- [ ] Pass adversarial isolation probe on the actual GitHub runner image
- [ ] Execute three controlled runs per candidate on the initial baseline task
- [ ] Add at least two more synthetic task families before selecting an architecture
- [ ] Review correctness, cost/usage, reliability, and security evidence
- [ ] Select the execution architecture only after reviewing measured results

## Phase 4 — controlled pilot
- [x] Synthetic-only test project prepared
- [ ] Adversarial and failure-mode tests reviewed
- [ ] Human review of every proposed change
- [ ] HOSSEINI considered only after independent validation and explicit connection approval
