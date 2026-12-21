import os

from cryptography.fernet import Fernet, InvalidToken


class SecretEncryptionError(RuntimeError):
    pass


def _fernet() -> Fernet:
    key = os.environ.get("APP_ENCRYPTION_KEY", "")
    if not key:
        raise SecretEncryptionError("APP_ENCRYPTION_KEY is not configured")
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, UnicodeEncodeError) as exc:
        raise SecretEncryptionError("APP_ENCRYPTION_KEY is invalid") from exc


def encrypt_secret(value: str) -> str:
    if not value:
        raise ValueError("Secret value is required")
    return _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_secret(ciphertext: str) -> str:
    try:
        return _fernet().decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError, UnicodeEncodeError) as exc:
        raise SecretEncryptionError("Encrypted secret cannot be decrypted") from exc
