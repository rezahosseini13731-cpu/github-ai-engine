# GitHub AI Engine

A private, multi-project AI coding-agent platform. The first intended managed project is HOSSEINI REAL ESTATE, but this repository is independent of the HOSSEINI application.

## Current status

**Early development — not deployed and not connected to any project repository.**

- FastAPI control-plane skeleton
- Pluggable model-provider interface; Cloudflare GLM-4.7-Flash is the temporary development provider
- Security primitives: Argon2 password hashing, short-lived JWT, TOTP/recovery-code helpers, project-scoped roles, Owner-approval primitives, and an in-memory audit hash-chain prototype
- Explicit repository allowlist registry (currently in-memory)
- Specialist role profiles: Project Manager, Developer, QA, Security
- No operational GitHub App integration, code execution, or production authentication middleware
- Agent merge and deployment are denied by policy
- No production credentials or customer/property data belong in this repository

## Development

Python 3.12+

```bash
python -m venv .venv
# activate the environment
pip install -e ".[dev]"
uvicorn app.main:app --reload
pytest
```

Health endpoint: `GET /health`.

## Design principles

1. Human approval before sensitive actions.
2. Sandboxed execution; never execute model-generated code on the control-plane host.
3. Least-privilege GitHub App permissions and short-lived credentials.
4. Tamper-evident audit events with durable append-only persistence required before deployment.
5. Provider-independent interfaces; model output is untrusted input.
6. No automatic PR merge or deployment.

See [Architecture](docs/ARCHITECTURE.md), [Security](docs/SECURITY.md), [Engine evaluation](docs/ENGINE_EVALUATION.md), and [Roadmap](docs/ROADMAP.md).
