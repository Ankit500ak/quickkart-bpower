import uuid
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class _EmailModel(BaseModel):
    email: str = Field(max_length=255)

    @field_validator("email")
    @classmethod
    def _email_looks_valid(cls, v: str) -> str:
        v = v.strip().lower()
        if "@" not in v or "." not in v.rsplit("@", 1)[-1]:
            raise ValueError("invalid email address")
        return v


class RegisterRequest(_EmailModel):
    name: str = Field(min_length=1, max_length=120)
    # Floor raised 6 → 8 (red-team F-05). Seeded demo accounts are
    # created directly, not via this schema, so they are unaffected.
    password: str = Field(min_length=8, max_length=128)
    role: Literal["customer", "vendor"] = "customer"
    phone: str | None = Field(default=None, max_length=20)
    # Required when role == "vendor" (enforced in the router).
    store_name: str | None = Field(default=None, max_length=160)


class LoginRequest(_EmailModel):
    password: str


class UserOut(BaseModel):
    id: uuid.UUID
    name: str
    email: str
    role: str
    phone: str | None = None

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
