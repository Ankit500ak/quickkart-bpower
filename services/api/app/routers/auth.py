from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.deps import get_current_user
from ..core.errors import bad_request, conflict, unauthorized
from ..core.security import create_access_token, hash_password, verify_password
from ..db.base import get_db
from ..models.users import User, UserCheckoutDetails, Vendor
from ..schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserOut
from ..schemas.commerce import AddressIn

router = APIRouter(prefix="/auth", tags=["auth"])


def _token_response(user: User) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(str(user.id), user.role),
        user=UserOut.model_validate(user),
    )


@router.post(
    "/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED
)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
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
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise unauthorized("Invalid email or password", code="invalid_credentials")
    if not user.is_active:
        raise unauthorized("Account is inactive", code="account_inactive")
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
