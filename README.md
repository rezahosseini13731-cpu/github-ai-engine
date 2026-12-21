# GitHub AI Engine

A private, multi-project AI coding-agent platform. The first intended managed project is HOSSEINI REAL ESTATE, but this repository is independent of the HOSSEINI application.

## Current status

**Early development — not deployed and not connected to any project repository.**

- FastAPI control-plane skeleton and replaceable model-provider interface.
- Cloudflare GLM-4.7-Flash is the temporary development model.
- Project-specific roles, Argon2 password hashing, short-lived JWT, TOTP/recovery-code helpers, encrypted MFA-secret storage, and database-backed login with account lockout.
- One-time platform Owner bootstrap, bearer authentication, current-user endpoint, and access-token revocation.
- SQLAlchemy schema and Alembic migration for users, projects, memberships, tasks, approvals, audit, agent runs, and revoked tokens.
- Persistent approval lifecycle and audit-chain append/verification services.
- Specialist role profiles and strict handoff/output contracts for Project Manager, Developer, QA, Security.
- Model-generated task plans through Cloudflare GLM-4.7-Flash, strict JSON/schema validation, dependency DAG checks, per-step budgets, versioned persistence, and exact-payload Owner approval.
- Planner token usage and conservative model-cost estimates are recorded against task budgets.
- No operational GitHub App integration, repository checkout, sandbox execution, or production deployment.
- Agent merge and deployment are denied by policy.
- No production credentials or customer/property data belong in this repository.

## Development

Python 3.12+

```bash
python -m venv .venv
# activate the environment
pip install -e ".[dev]"
cp .env.example .env
# Generate values for JWT_SECRET and APP_ENCRYPTION_KEY:
python -c "import secrets; print(secrets.token_urlsafe(48))"
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
# Put the generated values and one-time bootstrap credentials in .env.
alembic upgrade head
python -m app.bootstrap
uvicorn app.main:app --reload
pytest
```

The local default database is SQLite for development and tests. PostgreSQL is the target durable database; configure DATABASE_URL before applying migrations to PostgreSQL. The bootstrap command creates the first platform Owner and displays the TOTP secret and recovery codes once. Save them securely.

Authentication endpoints:
- `POST /auth/login`
- `GET /auth/me`
- `POST /auth/logout`

Project endpoints (platform Owner registration is restricted to GITHUB_ALLOWED_REPOSITORIES):
- `GET /projects`
- `GET /projects/{project_id}`
- `POST /projects`
- `POST /projects/{project_id}/memberships`
- `POST /projects/{project_id}/tasks`
- `GET /projects/{project_id}/tasks`
- `POST /tasks/{task_id}/cancel`
- `POST /tasks/{task_id}/plan` (submit a validated plan for Owner approval)
- `POST /tasks/{task_id}/plan/generate` (generate a bounded plan with Cloudflare GLM)
- `GET /tasks/{task_id}/plan` (list stored plan revisions)
- `GET /projects/{project_id}/approvals`
- `POST /approvals/{approval_id}/decision`

Health endpoint: `GET /health`.

## Security boundaries

- Never execute generated code on the FastAPI control-plane host.
- Require explicit Owner approval for agent write actions and PR creation.
- Agent merge and deployment are hard-denied.
- Model output and repository content are untrusted.
- Use isolated disposable execution environments when the sandbox milestone is implemented.
- This scaffold is not deployable; GitHub App integration, sandboxing, first project/membership administration, and end-to-end agent orchestration remain incomplete.

See [Architecture](docs/ARCHITECTURE.md), [Security](docs/SECURITY.md), [Engine evaluation](docs/ENGINE_EVALUATION.md), [Cloudflare smoke setup](docs/CLOUDFLARE_SETUP.md), [Implementation status](docs/IMPLEMENTATION_STATUS.md), and [Roadmap](docs/ROADMAP.md).
