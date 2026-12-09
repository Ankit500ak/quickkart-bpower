"""Customer cart (Task 2). One cart per customer; prices are read live
from product_prices (own platform) every time the cart is viewed, so the
cart can never show a stale price. Only sellable products (active,
approved vendor, own-platform price present) can be added."""

import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..core.deps import require_role
from ..core.errors import bad_request, conflict, not_found
from ..db.base import get_db
from ..models.catalog import Product
from ..models.orders import Cart, CartItem
from ..models.users import User
from ..schemas.commerce import CartItemAdd, CartItemOut, CartItemUpdate, CartOut
from ..services.pricing import delivery_fee_for, is_sellable, money, own_platform_price

router = APIRouter(prefix="/cart", tags=["cart"])


def _get_or_create_cart(db: Session, user: User) -> Cart:
    cart = db.scalar(
        select(Cart)
        .where(Cart.user_id == user.id)
        .options(selectinload(Cart.items))
    )
    if cart is None:
        cart = Cart(user_id=user.id)
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart


def _load_product(db: Session, product_id: uuid.UUID) -> Product | None:
    return db.scalar(
        select(Product)
        .where(Product.id == product_id)
        .options(selectinload(Product.vendor), selectinload(Product.inventory))
    )


def _check_sellable(db: Session, product: Product | None, product_id) -> Product:
    if product is None:
        raise not_found("Product not found")
    if not is_sellable(product) or own_platform_price(db, product.id) is None:
        raise bad_request(
            f"'{product.name}' is not sold on QuickKart",
            code="product_not_sellable",
        )
    return product


def _check_stock(product: Product, qty: int) -> None:
    stock = product.inventory.stock_qty if product.inventory else 0
    if qty > stock:
        raise conflict(
            f"Only {stock} unit(s) of '{product.name}' in stock",
            code="insufficient_stock",
        )


def _cart_out(db: Session, cart: Cart) -> CartOut:
    items: list[CartItemOut] = []
    total = Decimal("0")
    for item in sorted(cart.items, key=lambda i: i.created_at):
        product = _load_product(db, item.product_id)
        if product is None:
            continue
        price_row = own_platform_price(db, product.id)
        unit_price = price_row.price if price_row else Decimal("0")
        line_total = money(unit_price * item.qty)
        total += line_total
        items.append(
            CartItemOut(
                id=item.id,
                product_id=product.id,
                name=product.name,
                brand=product.brand,
                image_url=product.image_url,
                quantity_label=product.quantity_label,
                vendor_id=product.vendor_id,
                vendor_store=product.vendor.store_name if product.vendor else None,
                unit_price=unit_price,
                qty=item.qty,
                line_total=line_total,
                stock_available=product.inventory.stock_qty
                if product.inventory
                else None,
            )
        )
    items_total = money(total)
    fee = delivery_fee_for(items_total)
    return CartOut(
        items=items,
        total=items_total,
        delivery_fee=fee,
        payable_total=money(items_total + fee),
    )


@router.get("", response_model=CartOut)
def get_cart(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("customer")),
):
    return _cart_out(db, _get_or_create_cart(db, current_user))


@router.post("/items", response_model=CartOut)
def add_item(
    payload: CartItemAdd,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("customer")),
):
    product = _check_sellable(db, _load_product(db, payload.product_id), payload.product_id)
    cart = _get_or_create_cart(db, current_user)
    existing = next(
        (i for i in cart.items if i.product_id == product.id), None
    )
    new_qty = payload.qty + (existing.qty if existing else 0)
    _check_stock(product, new_qty)
    if existing:
        existing.qty = new_qty
    else:
        db.add(CartItem(cart_id=cart.id, product_id=product.id, qty=payload.qty))
    db.commit()
    db.refresh(cart)
    return _cart_out(db, cart)


@router.patch("/items/{item_id}", response_model=CartOut)
def update_item(
    item_id: uuid.UUID,
    payload: CartItemUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("customer")),
):
    cart = _get_or_create_cart(db, current_user)
    item = next((i for i in cart.items if i.id == item_id), None)
    if item is None:
        raise not_found("Cart item not found")
    product = _check_sellable(db, _load_product(db, item.product_id), item.product_id)
    _check_stock(product, payload.qty)
    item.qty = payload.qty
    db.commit()
    db.refresh(cart)
    return _cart_out(db, cart)


@router.delete("/items/{item_id}", response_model=CartOut)
def remove_item(
    item_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("customer")),
):
    cart = _get_or_create_cart(db, current_user)
    item = next((i for i in cart.items if i.id == item_id), None)
    if item is None:
        raise not_found("Cart item not found")
    db.delete(item)
    db.commit()
    db.refresh(cart)
    return _cart_out(db, cart)
