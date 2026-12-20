from fastapi import FastAPI

app = FastAPI(
    title="GitHub AI Engine",
    version="0.1.0",
    description="Private control plane for a human-supervised AI coding agent.",
)


@app.get("/health", tags=["operations"])
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "github-ai-engine"}
