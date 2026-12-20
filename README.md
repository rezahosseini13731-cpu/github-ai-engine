# GitHub AI Engine

A private, multi-project AI coding-agent platform. The first intended managed project is HOSSEINI REAL ESTATE, but this repository is independent of the HOSSEINI application.

## Current status

**Early development — not deployed and not connected to any project repository.**

- FastAPI control-plane skeleton and replaceable model-provider interface.
- Cloudflare GLM-4.7-Flash is the temporary development model.
- Project-specific roles, Argon2 password hashing, short-lived JWT, TOTP/recovery-code helpers, encrypted MFA-secret helper, and database-backed login with account lockout.
- SQLAlchemy schema and Alembic migration for users, projects, memberships, tasks, approvals, audit, and agent runs.
- Specialist role profiles: Project Manager, Developer, QA, Security.
- No operational GitHub App integration, repository checkout, sandbox execution, or production authentication middleware.
- Agent merge and deployment are denied by policy.
- No production credentials or customer/property data belong in this repository.

## Development

Python 3.12+

```bash
python -m venv .venv
# activate the environment
pip install -e ".[dev]"
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
pytest
```

The local default database is SQLite for development and tests. PostgreSQL is the target durable database; configure DATABASE_URL in your environment before applying migrations to PostgreSQL.

Health endpoint: `GET /health`.

## Security boundaries

- Never execute generated code on the FastAPI control-plane host.
- Require explicit Owner approval for agent write actions and PR creation.
- Agent merge and deployment are hard-denied.
- Model output and repository content are untrusted.
- Use isolated disposable execution environments when the sandbox milestone is implemented.
- This scaffold is not deployable; authentication routes, durable approval/audit services, GitHub App integration, and sandboxing remain incomplete.

See [Architecture](docs/ARCHITECTURE.md), [Security](docs/SECURITY.md), [Engine evaluation](docs/ENGINE_EVALUATION.md), [Implementation status](docs/IMPLEMENTATION_STATUS.md), and [Roadmap](docs/ROADMAP.md).
