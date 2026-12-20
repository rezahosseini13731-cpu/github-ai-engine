from dataclasses import dataclass
import os
import uuid

from dotenv import load_dotenv
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import User
from app.db.session import build_engine
from app.security.auth import generate_recovery_codes, hash_password, new_totp_secret
from app.security.crypto import encrypt_secret


@dataclass(frozen=True)
class BootstrapCredentials:
    user_id: str
    username: str
    totp_secret: str
    recovery_codes: tuple[str, ...]


def bootstrap_initial_owner(
    session: Session, *, username: str, password: str
) -> BootstrapCredentials:
    normalized_username = username.strip().lower()
    if not normalized_username or len(normalized_username) > 100:
        raise ValueError("Username must contain 1 to 100 characters")
    if session.scalar(select(func.count()).select_from(User)):
        raise RuntimeError("Bootstrap is only allowed when the user table is empty")

    totp_secret = new_totp_secret()
    recovery_codes, recovery_hashes = generate_recovery_codes()
    user_id = str(uuid.uuid4())
    owner = User(
        id=user_id,
        username=normalized_username,
        password_hash=hash_password(password),
        is_active=True,
        is_platform_owner=True,
        totp_secret_ciphertext=encrypt_secret(totp_secret),
        totp_enabled=True,
        recovery_code_hashes=recovery_hashes,
    )
    session.add(owner)
    session.flush()
    return BootstrapCredentials(
        user_id=user_id,
        username=normalized_username,
        totp_secret=totp_secret,
        recovery_codes=tuple(recovery_codes),
    )


def main() -> None:
    load_dotenv(override=False)
    username = os.environ.get("BOOTSTRAP_OWNER_USERNAME", "")
    password = os.environ.get("BOOTSTRAP_OWNER_PASSWORD", "")
    if not username or not password:
        raise SystemExit(
            "Set BOOTSTRAP_OWNER_USERNAME and BOOTSTRAP_OWNER_PASSWORD in the environment."
        )

    engine = build_engine()
    with Session(engine) as session:
        with session.begin():
            credentials = bootstrap_initial_owner(
                session, username=username, password=password
            )

    print("Initial platform Owner created.")
    print(f"Username: {credentials.username}")
    print("Add this TOTP secret to an authenticator now; it is not stored in plaintext:")
    print(credentials.totp_secret)
    print("Save these recovery codes offline. They are shown only once:")
    for code in credentials.recovery_codes:
        print(code)
    print("Remove BOOTSTRAP_OWNER_PASSWORD from the environment after setup.")


if __name__ == "__main__":
    main()
