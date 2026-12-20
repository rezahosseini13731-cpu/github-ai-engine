import pytest

from app.security.auth import (
    consume_recovery_code, decode_access_token, generate_recovery_codes,
    hash_password, issue_access_token, new_totp_secret, verify_password,
    verify_totp, _totp_code,
)


def test_password_hashing() -> None:
    encoded = hash_password("correct horse battery staple")
    assert verify_password("correct horse battery staple", encoded)
    assert not verify_password("wrong password", encoded)


def test_jwt_requires_strong_secret_and_round_trips(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JWT_SECRET", "x" * 48)
    token = issue_access_token(user_id="owner-1", role="owner", project_ids=["p2", "p1"])
    claims = decode_access_token(token)
    assert claims["sub"] == "owner-1"
    assert claims["project_ids"] == ["p1", "p2"]


def test_jwt_rejects_unknown_roles(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JWT_SECRET", "x" * 48)
    with pytest.raises(ValueError, match="Unknown role"):
        issue_access_token(user_id="u1", role="superuser", project_ids=[])


def test_jwt_fails_closed_without_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        issue_access_token(user_id="owner-1", role="owner", project_ids=[])


def test_totp_verification() -> None:
    secret = new_totp_secret()
    timestamp = 1_800_000_000
    code = _totp_code(secret, timestamp // 30)
    assert verify_totp(secret, code, at_time=timestamp)
    assert not verify_totp(secret, "not-a-code", at_time=timestamp)


def test_recovery_codes_are_one_time() -> None:
    plain, hashed = generate_recovery_codes(2)
    ok, remaining = consume_recovery_code(plain[0], hashed)
    assert ok and len(remaining) == 1
    ok_again, _ = consume_recovery_code(plain[0], remaining)
    assert not ok_again
