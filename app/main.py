from dotenv import load_dotenv

# Load local development settings before importing modules that initialize configuration.
load_dotenv(override=False)

from fastapi import FastAPI

from app.api.routes.auth import router as auth_router
from app.api.routes.projects import router as projects_router
from app.api.routes.tasks import router as tasks_router
from app.api.routes.approvals import router as approvals_router
from app.api.routes.plans import router as plans_router

app = FastAPI(
    title="GitHub AI Engine",
    version="0.1.0",
    description="Private control plane for a human-supervised AI coding agent.",
)

app.include_router(auth_router)
app.include_router(projects_router)
app.include_router(tasks_router)
app.include_router(approvals_router)
app.include_router(plans_router)


@app.get("/health", tags=["operations"])
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "github-ai-engine"}
