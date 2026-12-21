import pytest
from cryptography.fernet import Fernet

from app.security.crypto import (
    SecretEncryptionError, decrypt_secret, encrypt_secret,
)


def test_secret_encryption_round_trip(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENCRYPTION_KEY", Fernet.generate_key().decode("ascii"))
    encrypted = encrypt_secret("totp-secret")
    assert encrypted != "totp-secret"
    assert decrypt_secret(encrypted) == "totp-secret"


def test_secret_encryption_fails_closed_without_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("APP_ENCRYPTION_KEY", raising=False)
    with pytest.raises(SecretEncryptionError):
        encrypt_secret("totp-secret")
