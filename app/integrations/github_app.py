from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import hmac
import os
import re
import time

import httpx
import jwt


_REPOSITORY_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_READ_ONLY_PERMISSIONS = {
    "contents": "read",
    "metadata": "read",
    "pull_requests": "read",
}


class GitHubAppConfigurationError(RuntimeError):
    pass


@dataclass(frozen=True)
class InstallationToken:
    token: str
    expires_at: datetime
    permissions: dict[str, str]


class GitHubAppClient:
    """Read-only GitHub App token broker; no repository write methods are exposed."""

    def __init__(
        self, *, api_base_url: str = "https://api.github.com",
        transport: httpx.AsyncBaseTransport | None = None,
        timeout_seconds: float = 20.0,
    ) -> None:
        self.app_id = os.environ.get("GITHUB_APP_ID", "")
        self.installation_id = os.environ.get("GITHUB_APP_INSTALLATION_ID", "")
        self.private_key = os.environ.get("GITHUB_APP_PRIVATE_KEY", "").replace("\\n", "\n")
        self.api_base_url = api_base_url.rstrip("/")
        self.transport = transport
        self.timeout_seconds = timeout_seconds

    def _app_jwt(self) -> str:
        if not self.app_id.isdigit() or not self.installation_id.isdigit() or not self.private_key:
            raise GitHubAppConfigurationError("GitHub App credentials are not configured")
        now = int(time.time())
        claims = {
            "iat": now - 60,
            "exp": now + 9 * 60,
            "iss": self.app_id,
        }
        try:
            return jwt.encode(claims, self.private_key, algorithm="RS256")
        except Exception as exc:
            raise GitHubAppConfigurationError("GitHub App private key is invalid") from exc

    async def create_readonly_installation_token(
        self, *, repositories: list[str], allowed_repositories: set[str],
    ) -> InstallationToken:
        if not repositories or len(repositories) > 50:
            raise ValueError("Provide between 1 and 50 repositories")
        normalized_allowed = {name.lower() for name in allowed_repositories}
        normalized_requested: list[str] = []
        for name in repositories:
            if not _REPOSITORY_PATTERN.fullmatch(name):
                raise ValueError("Invalid GitHub repository name")
            if name.lower() not in normalized_allowed:
                raise PermissionError("Repository is not registered in the project allowlist")
            if name.lower() not in normalized_requested:
                normalized_requested.append(name.lower())

        url = (
            f"{self.api_base_url}/app/installations/"
            f"{self.installation_id}/access_tokens"
        )
        headers = {
            "Authorization": f"Bearer {self._app_jwt()}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        payload = {
            "repositories": normalized_requested,
            "permissions": _READ_ONLY_PERMISSIONS,
        }
        async with httpx.AsyncClient(
            timeout=self.timeout_seconds, transport=self.transport
        ) as client:
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            body = response.json()

        token = body.get("token")
        expires_at_raw = body.get("expires_at")
        permissions = body.get("permissions")
        if not isinstance(token, str) or not token:
            raise RuntimeError("GitHub returned an invalid installation token")
        if not isinstance(expires_at_raw, str) or not isinstance(permissions, dict):
            raise RuntimeError("GitHub returned an invalid installation-token response")
        if any(
            key not in _READ_ONLY_PERMISSIONS or value not in {"read", "none"}
            for key, value in permissions.items()
        ):
            raise RuntimeError("GitHub returned permissions outside the read-only contract")
        expires_at = datetime.fromisoformat(expires_at_raw.replace("Z", "+00:00"))
        if expires_at.tzinfo is None or expires_at <= datetime.now(timezone.utc):
            raise RuntimeError("GitHub returned an expired installation token")
        return InstallationToken(
            token=token,
            expires_at=expires_at,
            permissions={str(key): str(value) for key, value in permissions.items()},
        )


def verify_webhook_signature(*, secret: str, body: bytes, signature: str | None) -> bool:
    if len(secret.encode("utf-8")) < 32 or not signature:
        return False
    if not signature.startswith("sha256="):
        return False
    digest = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    expected = f"sha256={digest}"
    return hmac.compare_digest(expected, signature)
