"""Manual Cloudflare GLM smoke test; never prints credentials or prompt content."""
import asyncio
import json
import os

import httpx

from app.providers.cloudflare import CloudflareWorkersAIProvider


async def main() -> None:
    if not os.environ.get("CLOUDFLARE_ACCOUNT_ID") or not os.environ.get("CLOUDFLARE_API_TOKEN"):
        raise SystemExit("Set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN as environment secrets.")

    provider = CloudflareWorkersAIProvider(timeout_seconds=20)
    try:
        reply = await provider.generate(
            system="Return only the exact JSON object requested by the user. No markdown.",
            prompt='Return exactly {"status":"ok"} and nothing else.',
        )
    except httpx.HTTPStatusError as exc:
        raise SystemExit(f"Cloudflare request failed with HTTP {exc.response.status_code}.") from None
    except Exception as exc:
        raise SystemExit(
            f"Cloudflare smoke failed ({type(exc).__name__}); credentials and response data were not printed."
        ) from None

    try:
        payload = json.loads(reply.text)
    except (TypeError, ValueError):
        raise SystemExit("Cloudflare returned a non-JSON response.") from None
    if payload != {"status": "ok"}:
        raise SystemExit("Cloudflare returned an unexpected smoke-test payload.")
    if reply.input_tokens is None or reply.output_tokens is None or reply.cost_usd is None:
        raise SystemExit("Cloudflare response did not include auditable usage.")

    print(
        "Cloudflare GLM smoke passed: "
        f"model={reply.model} input_tokens={reply.input_tokens} "
        f"output_tokens={reply.output_tokens} estimated_cost_usd={reply.cost_usd}"
    )


if __name__ == "__main__":
    asyncio.run(main())
