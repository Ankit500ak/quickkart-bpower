"""Customer address book: multiple saved addresses, one default,
chosen at checkout by id. Every route is scoped to the caller's own
addresses — another customer's address id is a 404, not a 403 (same
existence-hiding rule as orders)."""

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.deps import get_current_user
from ..core.errors import not_found
from ..db.base import get_db
from ..models.users import User, UserAddress
from ..schemas.commerce import AddressBookIn, AddressBookOut, AddressBookUpdate

router = APIRouter(prefix="/auth/me/addresses", tags=["addresses"])


def _out(address: UserAddress) -> AddressBookOut:
    return AddressBookOut(
        id=address.id,
        label=address.label,
        name=address.name,
        phone=address.phone,
        line1=address.line1,
        city=address.city,
        pincode=address.pincode,
        is_default=address.is_default,
    )


def _mine(db: Session, user: User) -> list[UserAddress]:
    return list(
        db.scalars(
            select(UserAddress)
            .where(UserAddress.user_id == user.id)
            .order_by(UserAddress.is_default.desc(), UserAddress.created_at)
        )
    )


def _own(db: Session, user: User, address_id: uuid.UUID) -> UserAddress:
    address = db.get(UserAddress, address_id)
    if address is None or address.user_id != user.id:
        raise not_found("Address not found")
    return address


def _clear_defaults(db: Session, user: User, keep_id: uuid.UUID | None) -> None:
    for other in _mine(db, user):
        if other.id != keep_id and other.is_default:
            other.is_default = False


@router.get("", response_model=list[AddressBookOut])
def list_addresses(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return [_out(a) for a in _mine(db, current_user)]


@router.post("", response_model=AddressBookOut, status_code=status.HTTP_201_CREATED)
def create_address(
    payload: AddressBookIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    existing = _mine(db, current_user)
    address = UserAddress(
        user_id=current_user.id,
        label=payload.label,
        name=payload.name,
        phone=payload.phone,
        line1=payload.line1,
        city=payload.city,
        pincode=payload.pincode,
        # The first address a customer saves becomes the default.
        is_default=payload.is_default or not existing,
    )
    db.add(address)
    db.flush()
    if address.is_default:
        _clear_defaults(db, current_user, address.id)
    db.commit()
    db.refresh(address)
    return _out(address)


@router.patch("/{address_id}", response_model=AddressBookOut)
def update_address(
    address_id: uuid.UUID,
    payload: AddressBookUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    address = _own(db, current_user, address_id)
    for field_name, value in payload.model_dump(exclude_unset=True).items():
        setattr(address, field_name, value)
    if address.is_default:
        _clear_defaults(db, current_user, address.id)
    db.commit()
    db.refresh(address)
    return _out(address)


@router.delete("/{address_id}")
def delete_address(
    address_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    address = _own(db, current_user, address_id)
    was_default = address.is_default
    db.delete(address)
    db.flush()
    if was_default:
        # Promote the oldest remaining address so the book always
        # has a default while it is non-empty.
        remaining = _mine(db, current_user)
        if remaining:
            remaining[0].is_default = True
    db.commit()
    return {"status": "deleted", "address_id": str(address_id)}
