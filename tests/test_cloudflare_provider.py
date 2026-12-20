import pytest

from app.providers.cloudflare import CloudflareWorkersAIProvider


@pytest.mark.asyncio
async def test_provider_requires_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    provider = CloudflareWorkersAIProvider()

    with pytest.raises(RuntimeError, match="credentials are not configured"):
        await provider.generate(system="system", prompt="hello")
