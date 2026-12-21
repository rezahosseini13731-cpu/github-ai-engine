# Architecture

## Intended production shape

~~~text
Human / Owner
    |
Approval & policy layer
    |
FastAPI control plane (this repository)
    |-- project registry and task state
    |-- planner / specialist roles (Developer, QA, Security, Project Manager)
    |-- model-provider interface
    |-- GitHub App integration (least privilege)
    |-- append-only audit trail
    |
Isolated job runner (separate disposable VM)
    |
Project checkout -> tests / static analysis -> proposed patch
    |
Human-reviewed Pull Request
~~~

## Trust boundaries

- The control plane coordinates work; it must not run untrusted project code.
- Each job runner is isolated, disposable, resource-limited, and scoped to one task and repository.
- Model output is untrusted. Validate structured outputs against strict schemas and policy before acting.
- GitHub credentials are short-lived where possible and scoped to the selected repository.
- The agent may prepare branches and pull requests only after the relevant capability is explicitly enabled.
- Merge and deployment remain human-controlled.

## Benchmark-only execution path

The OpenHands/OpenCode benchmark is a separate synthetic-only experiment, not the production control plane:

~~~text
GitHub workflow_dispatch (OIDC)
    |
Fresh GitHub-hosted VM per candidate job
    |
Trusted runner-side token issuer and Unix-socket model broker
    |                         |
    |                  Cloudflare runtime gateway
    |                         |
    |                  GLM-4.7-Flash (allowlisted)
    |
Networkless proxy sidecar (only broker Unix socket)
    |
Agent container (UID 10001, read-only root, tmpfs fixture)
    |
Stopped container -> safe source inspection
    |
Separate no-network evaluator container (read-only candidate source)
~~~

The candidate has no GitHub/OIDC/Cloudflare credentials, no Docker socket, no evaluator tests, no host mounts, and no general network egress. Its writable project workspace contains only synthetic benchmark files; the container image also carries pinned agent/runtime dependencies and non-secret configuration. The live gateway smoke test is verified; the candidate isolation and live comparisons remain pending the manual benchmark workflow.

## Initial implementation boundary

The FastAPI control-plane scaffold still contains only a health endpoint and a provider interface/adapter. It does not yet implement task orchestration, GitHub App authentication, repository checkout, production sandbox lifecycle, approvals, or audit persistence. The deployed credential gateway and benchmark harness are separate components and do not make the control plane production-ready.
