from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.deps import get_current_user
from ..core.errors import bad_request, conflict, too_many_requests, unauthorized
from ..core.rate_limit import (
    login_account_limiter,
    login_failure_limiter,
    register_attempt_limiter,
)
from ..core.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    hash_password,
    verify_password,
)
from ..db.base import get_db
from ..models.users import User, UserCheckoutDetails, Vendor
from ..schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserOut
from ..schemas.commerce import AddressIn

router = APIRouter(prefix="/auth", tags=["auth"])


def _client_ip(request: Request) -> str:
    """Best-effort client IP for throttling. The API runs behind
    Render's proxy, so the first X-Forwarded-For entry is the real
    client; direct/local traffic falls back to the socket peer."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _token_response(user: User) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(str(user.id), user.role),
        user=UserOut.model_validate(user),
    )


@router.post(
    "/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED
)
def register(
    payload: RegisterRequest, request: Request, db: Session = Depends(get_db)
):
    ip = _client_ip(request)
    if register_attempt_limiter.is_limited(ip):
        raise too_many_requests(
            "Too many sign-ups from this network — please try again later"
        )
    register_attempt_limiter.record(ip)
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise conflict("An account with this email already exists", code="email_exists")
    if payload.role == "vendor" and not payload.store_name:
        raise bad_request(
            "store_name is required when registering as a vendor",
            code="store_name_required",
        )

    user = User(
        name=payload.name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        phone=payload.phone,
    )
    db.add(user)
    db.flush()  # assign user.id before creating the vendor profile

    if payload.role == "vendor":
        # New vendors start as 'pending' — an admin must approve before
        # they can sell (enforced server-side on vendor routes).
        db.add(
            Vendor(user_id=user.id, store_name=payload.store_name, status="pending")
        )
    db.commit()
    db.refresh(user)
    return _token_response(user)


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest, request: Request, db: Session = Depends(get_db)
):
    # Throttle BEFORE any credential work: too many recent failures
    # for this (email, IP) pair → 429 (red-team I-04). Success clears
    # the pair's counter, so a user who finally remembers their
    # password is not punished for earlier typos.
    throttle_key = f"{payload.email}|{_client_ip(request)}"
    if login_failure_limiter.is_limited(
        throttle_key
    ) or login_account_limiter.is_limited(payload.email):
        raise too_many_requests(
            "Too many failed login attempts — please wait a few minutes "
            "and try again"
        )
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None:
        # Burn the same bcrypt time as a real verification so response
        # timing does not reveal that the email is unregistered (I-07).
        verify_password(payload.password, DUMMY_PASSWORD_HASH)
        login_failure_limiter.record(throttle_key)
        login_account_limiter.record(payload.email)
        raise unauthorized("Invalid email or password", code="invalid_credentials")
    if not verify_password(payload.password, user.password_hash):
        login_failure_limiter.record(throttle_key)
        login_account_limiter.record(payload.email)
        raise unauthorized("Invalid email or password", code="invalid_credentials")
    if not user.is_active:
        raise unauthorized("Account is inactive", code="account_inactive")
    login_failure_limiter.clear(throttle_key)
    login_account_limiter.clear(payload.email)
    return _token_response(user)


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return current_user


@router.get("/me/checkout-details", response_model=AddressIn | None)
def my_checkout_details(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """The delivery details saved from the user's last checkout (for
    prefilling the checkout form), or null when they have never
    completed one. Written by the checkout endpoint at order time —
    there is deliberately no separate write endpoint, so the saved
    copy can only ever be details that passed checkout validation."""
    row = db.get(UserCheckoutDetails, current_user.id)
    if row is None:
        return None
    return AddressIn(
        name=row.name,
        phone=row.phone,
        line1=row.line1,
        city=row.city,
        pincode=row.pincode,
    )
