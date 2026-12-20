# Architecture

## Intended shape

```text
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
Isolated job runner (separate disposable environment)
    |
Project checkout -> tests / static analysis -> proposed patch
    |
Human-reviewed Pull Request
```

## Trust boundaries

- The control plane coordinates work; it must not run untrusted project code.
- Each job runner is isolated, disposable, resource-limited, and scoped to one task and repository.
- Model output is untrusted. Validate structured outputs against strict schemas and policy before acting.
- GitHub credentials are short-lived where possible and scoped to the selected repository.
- The agent may prepare branches and pull requests only after the relevant capability is explicitly enabled.
- Merge and deployment remain human-controlled.

## Initial implementation boundary

This first scaffold contains only a health endpoint and a provider interface/adapter. It does not yet implement task orchestration, GitHub App authentication, repository checkout, sandboxing, approvals, or audit persistence.
