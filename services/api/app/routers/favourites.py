"""Server-side favourites (the storefront heart, persisted):
list / add / remove for the signed-in customer. Adding is
idempotent — tapping the heart twice never duplicates or errors."""

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..core.deps import require_role
from ..core.errors import not_found
from ..db.base import get_db
from ..models.catalog import Product, ProductPrice
from ..models.users import Favourite, User
from ..schemas.catalog import ProductOut
from .catalog import _to_product_out

router = APIRouter(prefix="/favourites", tags=["favourites"])


def _load_product(db: Session, product_id: uuid.UUID) -> Product | None:
    return db.scalar(
        select(Product)
        .where(Product.id == product_id)
        .options(
            selectinload(Product.prices).selectinload(ProductPrice.platform),
            selectinload(Product.category),
            selectinload(Product.inventory),
            selectinload(Product.vendor),
        )
    )


@router.get("", response_model=list[ProductOut])
def list_favourites(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("customer")),
):
    favourites = db.scalars(
        select(Favourite)
        .where(Favourite.user_id == current_user.id)
        .order_by(Favourite.created_at.desc())
    )
    out = []
    for favourite in favourites:
        product = _load_product(db, favourite.product_id)
        if product is not None:
            out.append(_to_product_out(product))
    return out


@router.post(
    "/{product_id}", response_model=ProductOut, status_code=status.HTTP_201_CREATED
)
def add_favourite(
    product_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("customer")),
):
    product = _load_product(db, product_id)
    if product is None:
        raise not_found("Product not found")
    existing = db.scalar(
        select(Favourite).where(
            Favourite.user_id == current_user.id,
            Favourite.product_id == product_id,
        )
    )
    if existing is None:
        db.add(Favourite(user_id=current_user.id, product_id=product_id))
        db.commit()
    return _to_product_out(product)


@router.delete("/{product_id}")
def remove_favourite(
    product_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("customer")),
):
    favourite = db.scalar(
        select(Favourite).where(
            Favourite.user_id == current_user.id,
            Favourite.product_id == product_id,
        )
    )
    if favourite is None:
        raise not_found("Favourite not found")
    db.delete(favourite)
    db.commit()
    return {"status": "removed", "product_id": str(product_id)}
