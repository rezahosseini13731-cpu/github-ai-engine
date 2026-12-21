import os
from decimal import Decimal, ROUND_CEILING

import httpx

from app.providers.base import ModelReply


_MODEL = "@cf/zai-org/glm-4.7-flash"
_INPUT_USD_PER_MILLION = Decimal("0.0605")
_OUTPUT_USD_PER_MILLION = Decimal("0.40")
_MILLION = Decimal("1000000")


class CloudflareWorkersAIProvider:
    """Text-only adapter with token usage and model-specific cost estimation."""

    def __init__(self, *, timeout_seconds: float = 30.0) -> None:
        self.account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
        self.api_token = os.environ.get("CLOUDFLARE_API_TOKEN")
        self.model = os.environ.get("CLOUDFLARE_MODEL", _MODEL)
        self.timeout_seconds = timeout_seconds

    async def generate(self, *, system: str, prompt: str) -> ModelReply:
        if not self.account_id or not self.api_token:
            raise RuntimeError("Cloudflare provider credentials are not configured")
        if self.model != _MODEL:
            raise RuntimeError("No verified cost schedule is configured for this Cloudflare model")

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
            "max_completion_tokens": 3000,
            "temperature": 0.2,
            "stream": False,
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
            usage = body["usage"]
            input_tokens = usage["prompt_tokens"]
            output_tokens = usage["completion_tokens"]
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError("Cloudflare response omitted required text or usage fields") from exc

        if not isinstance(text, str):
            raise RuntimeError("Cloudflare returned non-text model content")
        if (
            isinstance(input_tokens, bool) or not isinstance(input_tokens, int) or input_tokens < 0
            or isinstance(output_tokens, bool) or not isinstance(output_tokens, int) or output_tokens < 0
        ):
            raise RuntimeError("Cloudflare returned invalid token usage")

        cost = (
            Decimal(input_tokens) * _INPUT_USD_PER_MILLION
            + Decimal(output_tokens) * _OUTPUT_USD_PER_MILLION
        ) / _MILLION
        return ModelReply(
            text=text,
            provider="cloudflare",
            model=self.model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost.quantize(Decimal("0.000001"), rounding=ROUND_CEILING),
        )
