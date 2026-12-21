"""Security primitives. Persistence and account lifecycle are intentionally separate."""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
import struct
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from jwt import InvalidTokenError

from app.security.roles import Role

_password_hasher = PasswordHasher()


class AuthenticationError(ValueError):
    pass


def hash_password(password: str) -> str:
    if len(password) < 12:
        raise ValueError("Password must contain at least 12 characters")
    if len(password) > 1024:
        raise ValueError("Password is too long")
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError, TypeError):
        return False


def _jwt_config() -> tuple[str, str, str]:
    secret = os.environ.get("JWT_SECRET", "")
    issuer = os.environ.get("JWT_ISSUER", "github-ai-engine")
    audience = os.environ.get("JWT_AUDIENCE", "github-ai-engine-api")
    if len(secret.encode("utf-8")) < 32:
        raise RuntimeError("JWT_SECRET must be configured with at least 32 bytes")
    return secret, issuer, audience


def issue_access_token(
    *, user_id: str, project_roles: dict[str, str], platform_owner: bool = False,
    expires_minutes: int = 10
) -> str:
    if not user_id or expires_minutes < 1 or expires_minutes > 30:
        raise ValueError("Invalid access-token parameters")
    if not project_roles and not platform_owner:
        raise ValueError("At least one project role or platform Owner scope is required")
    canonical_roles: dict[str, str] = {}
    for project_id, role in project_roles.items():
        if not isinstance(project_id, str) or not project_id:
            raise ValueError("Project IDs must be non-empty strings")
        try:
            canonical_roles[project_id] = Role(role).value
        except ValueError as exc:
            raise ValueError(f"Unknown role for project {project_id}") from exc

    secret, issuer, audience = _jwt_config()
    now = datetime.now(timezone.utc)
    claims: dict[str, Any] = {
        "sub": user_id,
        "project_roles": canonical_roles,
        "platform_owner": platform_owner,
        "token_use": "access",
        "iss": issuer,
        "aud": audience,
        "iat": now,
        "nbf": now,
        "exp": now + timedelta(minutes=expires_minutes),
        "jti": secrets.token_urlsafe(16),
    }
    return jwt.encode(claims, secret, algorithm="HS256")


def decode_access_token(token: str) -> dict[str, Any]:
    secret, issuer, audience = _jwt_config()
    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            issuer=issuer,
            audience=audience,
            options={"require": ["exp", "iat", "sub", "iss", "aud", "jti"]},
        )
    except InvalidTokenError as exc:
        raise AuthenticationError("Invalid or expired access token") from exc
    if claims.get("token_use") != "access":
        raise AuthenticationError("Token is not an access token")
    project_roles = claims.get("project_roles")
    if not isinstance(project_roles, dict):
        raise AuthenticationError("Invalid project role scope")
    if not project_roles and claims.get("platform_owner") is not True:
        raise AuthenticationError("Invalid project role scope")
    if not isinstance(claims.get("platform_owner"), bool):
        raise AuthenticationError("Invalid platform Owner scope")
    try:
        for project_id, role in project_roles.items():
            if not isinstance(project_id, str) or not project_id:
                raise ValueError("invalid project id")
            Role(role)
    except ValueError as exc:
        raise AuthenticationError("Invalid project role scope") from exc
    return claims


def new_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _totp_code(secret: str, counter: int) -> str:
    padded = secret + "=" * ((8 - len(secret) % 8) % 8)
    key = base64.b32decode(padded, casefold=True)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    binary = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return f"{binary % 1_000_000:06d}"


def verify_totp(secret: str, code: str, *, at_time: float | None = None) -> bool:
    if not code.isdigit() or len(code) != 6:
        return False
    timestamp = time.time() if at_time is None else at_time
    counter = int(timestamp // 30)
    try:
        return any(
            hmac.compare_digest(_totp_code(secret, counter + drift), code)
            for drift in (-1, 0, 1)
        )
    except (ValueError, base64.binascii.Error):
        return False


def generate_recovery_codes(count: int = 10) -> tuple[list[str], list[str]]:
    if count < 1 or count > 20:
        raise ValueError("Recovery-code count must be between 1 and 20")
    plain = [secrets.token_urlsafe(12) for _ in range(count)]
    hashed = [_password_hasher.hash(code) for code in plain]
    return plain, hashed


def consume_recovery_code(code: str, hashed_codes: list[str]) -> tuple[bool, list[str]]:
    """Return a new list with the matching one-time code removed."""
    for index, encoded in enumerate(hashed_codes):
        if verify_password(code, encoded):
            return True, hashed_codes[:index] + hashed_codes[index + 1 :]
    return False, list(hashed_codes)
