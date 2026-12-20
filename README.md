# GitHub AI Engine

A private, multi-project AI coding-agent platform. The first intended managed project is HOSSEINI REAL ESTATE, but this repository is independent of the HOSSEINI application.

## Current status

**Scaffold only — not deployed and not connected to any project repository.**

- FastAPI control-plane skeleton
- Pluggable model-provider interface
- Cloudflare Workers AI is the temporary development provider target
- No repository write access, code execution, pull-request creation, merge, or deployment automation is enabled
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
4. Immutable audit events for consequential actions.
5. Provider-independent interfaces; model output is untrusted input.
6. No automatic PR merge or deployment.

See [Architecture](docs/ARCHITECTURE.md), [Security](docs/SECURITY.md), and [Roadmap](docs/ROADMAP.md).
