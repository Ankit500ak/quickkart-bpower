"""Password hashing (bcrypt) and JWT issuing/verification.

Kept deliberately small and standard: no hand-rolled crypto beyond calling
the bcrypt and PyJWT libraries.
"""

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from .config import settings


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


# A real bcrypt hash of a throwaway password. Login verifies against
# this when the email does not exist, so the unknown-email path costs
# the same bcrypt time as the wrong-password path and response timing
# no longer reveals whether an account exists (red-team I-07).
DUMMY_PASSWORD_HASH = (
    "$2b$12$Okdq74RGxHK3rB1RBeKYKOKaZtxMe3kPldApeI9.keywi/54G4Ife"
)


def create_access_token(user_id: str, role: str) -> str:
    """JWT carrying the user id (sub) and role claim, with expiry."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "role": role,
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict | None:
    try:
        return jwt.decode(
            token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
    except jwt.PyJWTError:
        return None
