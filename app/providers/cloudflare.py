import os

import httpx

from app.providers.base import ModelReply


class CloudflareWorkersAIProvider:
    """Minimal text-generation adapter; intentionally has no tool execution."""

    def __init__(self, *, timeout_seconds: float = 30.0) -> None:
        self.account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
        self.api_token = os.environ.get("CLOUDFLARE_API_TOKEN")
        self.model = os.environ.get("CLOUDFLARE_MODEL", "@cf/zai-org/glm-4.7-flash")
        self.timeout_seconds = timeout_seconds

    async def generate(self, *, system: str, prompt: str) -> ModelReply:
        if not self.account_id or not self.api_token:
            raise RuntimeError("Cloudflare provider credentials are not configured")

        url = (
            "https://api.cloudflare.com/client/v4/accounts/"
            f"{self.account_id}/ai/v1/chat/completions"
        )
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
        }
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            response = await client.post(
                url,
                headers={"Authorization": f"Bearer {self.api_token}"},
                json=payload,
            )
            response.raise_for_status()
            body = response.json()

        try:
            text = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError("Cloudflare returned an unexpected response shape") from exc

        if not isinstance(text, str):
            raise RuntimeError("Cloudflare returned non-text model content")

        return ModelReply(text=text, provider="cloudflare", model=self.model)
