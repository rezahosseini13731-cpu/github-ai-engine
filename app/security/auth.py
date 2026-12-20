"""Security primitives. Persistence and account lifecycle are intentionally separate."""
from __future__ import annotations

import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
import pyotp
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
    *, user_id: str, role: str, project_ids: list[str], expires_minutes: int = 10
) -> str:
    if not user_id or expires_minutes < 1 or expires_minutes > 30:
        raise ValueError("Invalid access-token parameters")
    try:
        canonical_role = Role(role).value
    except ValueError as exc:
        raise ValueError("Unknown role") from exc
    if any(not isinstance(item, str) or not item for item in project_ids):
        raise ValueError("Project IDs must be non-empty strings")

    secret, issuer, audience = _jwt_config()
    now = datetime.now(timezone.utc)
    claims: dict[str, Any] = {
        "sub": user_id,
        "role": canonical_role,
        "project_ids": sorted(set(project_ids)),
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
    if not isinstance(claims.get("project_ids"), list) or any(
        not isinstance(item, str) or not item for item in claims["project_ids"]
    ):
        raise AuthenticationError("Invalid project scope")
    try:
        Role(claims.get("role", ""))
    except ValueError as exc:
        raise AuthenticationError("Invalid token role") from exc
    return claims


def new_totp_secret() -> str:
    return pyotp.random_base32()


def verify_totp(secret: str, code: str) -> bool:
    if not code.isdigit() or len(code) != 6:
        return False
    return pyotp.TOTP(secret).verify(code, valid_window=1)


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
