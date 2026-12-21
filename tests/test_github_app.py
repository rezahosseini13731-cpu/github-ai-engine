from datetime import datetime, timedelta, timezone
import json

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app.integrations.github_app import (
    GitHubAppClient, GitHubAppConfigurationError, verify_webhook_signature,
)
import hashlib
import hmac


def make_private_key() -> tuple[str, str]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode("ascii")
    public_pem = key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("ascii")
    return private_pem, public_pem


def test_app_jwt_is_signed_and_short_lived(monkeypatch: pytest.MonkeyPatch) -> None:
    private_pem, public_pem = make_private_key()
    monkeypatch.setenv("GITHUB_APP_ID", "12345")
    monkeypatch.setenv("GITHUB_APP_INSTALLATION_ID", "98765")
    monkeypatch.setenv("GITHUB_APP_PRIVATE_KEY", private_pem)
    token = GitHubAppClient()._app_jwt()
    claims = jwt.decode(token, public_pem, algorithms=["RS256"], options={"verify_exp": False})
    assert claims["iss"] == "12345"
    assert claims["exp"] - claims["iat"] == 9 * 60 + 60


@pytest.mark.asyncio
async def test_installation_token_is_scoped_and_read_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    private_pem, _ = make_private_key()
    monkeypatch.setenv("GITHUB_APP_ID", "12345")
    monkeypatch.setenv("GITHUB_APP_INSTALLATION_ID", "98765")
    monkeypatch.setenv("GITHUB_APP_PRIVATE_KEY", private_pem)
    seen = {}

    async def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["payload"] = await request.aread()
        seen["authorization"] = request.headers["Authorization"]
        return httpx.Response(201, json={
            "token": "ghs_test_only",
            "expires_at": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
            "permissions": {"contents": "read", "metadata": "read", "pull_requests": "read"},
        })

    client = GitHubAppClient(transport=httpx.MockTransport(handler))
    result = await client.create_readonly_installation_token(
        repositories=["Org/Repo"],
        allowed_repositories={"org/repo"},
    )
    assert result.token == "ghs_test_only"
    assert result.permissions["contents"] == "read"
    assert "access_tokens" in seen["url"]
    assert seen["authorization"].startswith("Bearer ")
    payload = json.loads(seen["payload"])
    assert payload["repositories"] == ["org/repo"]
    assert payload["permissions"]["contents"] == "read"


@pytest.mark.asyncio
async def test_installation_token_rejects_repository_outside_allowlist(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    private_pem, _ = make_private_key()
    monkeypatch.setenv("GITHUB_APP_ID", "12345")
    monkeypatch.setenv("GITHUB_APP_INSTALLATION_ID", "98765")
    monkeypatch.setenv("GITHUB_APP_PRIVATE_KEY", private_pem)
    client = GitHubAppClient()
    with pytest.raises(PermissionError):
        await client.create_readonly_installation_token(
            repositories=["org/other"], allowed_repositories={"org/allowed"}
        )


def test_webhook_signature_verification() -> None:
    secret = "s" * 40
    body = b'{"action":"opened"}'
    signature = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    assert verify_webhook_signature(secret=secret, body=body, signature=signature)
    assert not verify_webhook_signature(secret=secret, body=body, signature="sha256=bad")
    assert not verify_webhook_signature(secret="short", body=body, signature=signature)


def test_missing_app_credentials_fail_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_APP_ID", raising=False)
    monkeypatch.delenv("GITHUB_APP_INSTALLATION_ID", raising=False)
    monkeypatch.delenv("GITHUB_APP_PRIVATE_KEY", raising=False)
    with pytest.raises(GitHubAppConfigurationError):
        GitHubAppClient()._app_jwt()
