# Architecture

## Intended system

```text
Owner / Human
   | authenticated session + explicit approvals
   v
FastAPI control plane
   |-- Identity, roles, project-scoped policy
   |-- Task planner and lifecycle
   |-- Project registry / repository allowlist
   |-- Specialist agents: PM / Developer / QA / Security
   |-- Provider interface (Cloudflare GLM-4.7-Flash for development)
   |-- GitHub App adapter (least privilege)
   |-- Approval service + durable audit trail
   |
   | signed, scoped, short-lived job request
   v
Isolated disposable job runner (separate host / VM boundary)
   |-- one project + one task per workspace
   |-- restricted network, filesystem, CPU, memory, time
   |-- OpenHands or OpenCode runtime adapter (decision pending)
   |-- tests, static analysis, security checks
   v
Proposed patch -> Owner-reviewed Pull Request
   |
   +--> merge and deployment are outside agent authority
```

## Trust boundaries

- The FastAPI control plane must not execute untrusted project code.
- Each job runner is isolated, disposable, resource-limited, and scoped to one task and repository.
- Model output, repository files, issues, pull-request text, and dependency metadata are untrusted input.
- Structured model output must be schema-validated and checked against deterministic policy before any side effect.
- GitHub credentials are short-lived where possible and scoped to explicitly registered repositories.
- Write operations and PR creation require an Owner approval decision bound to the exact payload.
- Agent merge and deployment actions are denied regardless of agent role.
- Project membership is explicit; knowing a project identifier must not grant access to it.

## Current implementation boundary

The repository currently contains a minimal FastAPI health endpoint, a provider interface and Cloudflare adapter, security primitives (password hashing, JWT, TOTP/recovery-code helpers, role/project policy, payload-bound approvals, audit hash-chain), and specialist role profiles.

Authentication middleware, persistent storage, migrations, GitHub App integration, repository checkout, sandbox execution, and end-to-end task orchestration are not implemented yet. The in-memory audit chain and approval objects are prototypes, not durable controls.

## Design decisions

- Multi-project by design; HOSSEINI is only a future pilot project.
- Keep model providers replaceable.
- Keep the control plane separate from the execution runtime.
- Evaluate OpenHands SDK and OpenCode behind a common runtime interface before selecting either.
- No automatic PR merge or deployment.
