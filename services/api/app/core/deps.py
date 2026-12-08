"""FastAPI dependencies: current-user resolution and role enforcement.

RBAC lives here, server-side — the frontend hiding a button is never the
security boundary (see REVIEW probe 7).
"""

import uuid

from fastapi import Depends
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session

from ..db.base import get_db
from ..models.users import User
from .errors import forbidden, unauthorized
from .security import decode_access_token

_bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials=Depends(_bearer), db: Session = Depends(get_db)
) -> User:
    if credentials is None:
        raise unauthorized("Missing bearer token")
    payload = decode_access_token(credentials.credentials)
    if payload is None or "sub" not in payload:
        raise unauthorized("Invalid or expired token")
    try:
        user_id = uuid.UUID(payload["sub"])
    except (ValueError, TypeError):
        raise unauthorized("Invalid token subject")
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise unauthorized("User not found or inactive")
    return user


def require_role(*roles: str):
    """Dependency factory: allow only the given roles."""

    def dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            raise forbidden(
                f"Role '{current_user.role}' cannot access this resource",
                code="role_forbidden",
            )
        return current_user

    return dependency
