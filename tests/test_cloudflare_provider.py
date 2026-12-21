import pytest

from app.providers.cloudflare import CloudflareWorkersAIProvider


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def raise_for_status(self):
        return None

    def json(self):
        return self.body


class FakeClient:
    body = None
    last_request = None

    def __init__(self, *, timeout):
        self.timeout = timeout

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    async def post(self, url, *, headers, json):
        type(self).last_request = {"url": url, "headers": headers, "payload": json}
        return FakeResponse(type(self).body)


@pytest.mark.asyncio
async def test_provider_requires_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    provider = CloudflareWorkersAIProvider()
    with pytest.raises(RuntimeError, match="credentials are not configured"):
        await provider.generate(system="system", prompt="hello")


@pytest.mark.asyncio
async def test_provider_returns_usage_and_conservative_cost_estimate(monkeypatch):
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "account-test")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "token-test")
    FakeClient.body = {
        "choices": [{"message": {"content": '{"ok":true}'}}],
        "usage": {"prompt_tokens": 1000, "completion_tokens": 2000},
    }
    monkeypatch.setattr("app.providers.cloudflare.httpx.AsyncClient", FakeClient)
    reply = await CloudflareWorkersAIProvider().generate(system="system", prompt="safe test")
    assert reply.text == '{"ok":true}'
    assert reply.input_tokens == 1000
    assert reply.output_tokens == 2000
    assert str(reply.cost_usd) == "0.000861"
    assert FakeClient.last_request["payload"]["model"] == "@cf/zai-org/glm-4.7-flash"
    assert FakeClient.last_request["payload"]["stream"] is False


@pytest.mark.asyncio
async def test_provider_fails_closed_when_usage_is_missing(monkeypatch):
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "account-test")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "token-test")
    FakeClient.body = {"choices": [{"message": {"content": "{}"}}]}
    monkeypatch.setattr("app.providers.cloudflare.httpx.AsyncClient", FakeClient)
    with pytest.raises(RuntimeError, match="usage fields"):
        await CloudflareWorkersAIProvider().generate(system="system", prompt="safe test")


@pytest.mark.asyncio
async def test_provider_rejects_model_without_verified_cost_schedule(monkeypatch):
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "account-test")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "token-test")
    monkeypatch.setenv("CLOUDFLARE_MODEL", "@cf/other/model")
    with pytest.raises(RuntimeError, match="cost schedule"):
        await CloudflareWorkersAIProvider().generate(system="system", prompt="safe test")
