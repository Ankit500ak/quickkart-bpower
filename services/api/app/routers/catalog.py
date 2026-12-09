"""Catalog endpoints (public): marketplace listing, product detail,
categories. Marketplace listing = products priced on our own platform
(QuickKart) by an approved vendor (or platform-catalog items)."""

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..core.deps import get_optional_user
from ..core.errors import not_found
from ..core.search import (
    LIKE_ESCAPE,
    expand_search_terms,
    fuzzy_filter,
    like_pattern,
)
from ..db.base import get_db
from ..models.catalog import (
    Category,
    Platform,
    Product,
    ProductPrice,
    ProductPriceHistory,
)
from ..models.users import User
from ..schemas.catalog import (
    CategoryOut,
    PriceHistoryOut,
    ProductDetailOut,
    ProductListResponse,
    ProductOut,
)
from .compare import build_compare_out, is_public

router = APIRouter(tags=["catalog"])


def _own_platform_price(product: Product) -> ProductPrice | None:
    for p in product.prices:
        if not p.platform.is_external:
            return p
    return None


def _to_product_out(product: Product) -> ProductOut:
    own_price = _own_platform_price(product)
    return ProductOut(
        id=product.id,
        name=product.name,
        brand=product.brand,
        description=product.description,
        # The listing's own image (from the price row's payload) wins over
        # the canonical product image when both exist.
        image_url=(own_price.image_url if own_price else None) or product.image_url,
        quantity_label=product.quantity_label,
        category=product.category.name if product.category else None,
        category_slug=product.category.slug if product.category else None,
        vendor_store=product.vendor.store_name if product.vendor else None,
        price=own_price.price if own_price else None,
        mrp=own_price.mrp if own_price else None,
        in_stock=(product.inventory.stock_qty > 0) if product.inventory else None,
    )


def _marketplace_query():
    return (
        select(Product)
        .join(ProductPrice, ProductPrice.product_id == Product.id)
        .join(Platform, ProductPrice.platform_id == Platform.id)
        .where(
            Product.is_active.is_(True),
            Platform.is_external.is_(False),
        )
        .options(
            selectinload(Product.prices).selectinload(ProductPrice.platform),
            selectinload(Product.category),
            selectinload(Product.inventory),
            selectinload(Product.vendor),
        )
    )


@router.get("/products", response_model=ProductListResponse)
def list_products(
    search: str = Query(default=""),
    category: str | None = Query(default=None, description="Category slug"),
    sort: str = Query(default="name", pattern="^(name|price_asc|price_desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    def _fetch(with_search: bool) -> list[Product]:
        stmt = _marketplace_query()
        if with_search and search:
            # Exact substring on the query + its synonym expansions
            # (doodh -> milk, atta -> flour, …).
            condition = None
            for term in expand_search_terms(search):
                like = like_pattern(term)
                clause = Product.name.ilike(like, escape=LIKE_ESCAPE) | (
                    Product.brand.ilike(like, escape=LIKE_ESCAPE)
                )
                condition = clause if condition is None else condition | clause
            if condition is not None:
                stmt = stmt.where(condition)
        if category:
            stmt = stmt.join(Category, Product.category_id == Category.id).where(
                Category.slug == category
            )
        found = list(db.scalars(stmt).unique())
        # Only approved vendors sell in the marketplace (server-side
        # gate); vendor-less catalog items are comparison-only here.
        return [
            p
            for p in found
            if p.vendor is not None and p.vendor.status == "approved"
        ]

    products = _fetch(with_search=True)
    if search and not products:
        # Typo tolerance: nothing matched exactly, so rank the whole
        # (category-filtered) catalogue fuzzily instead of returning
        # an empty shelf.
        products = fuzzy_filter(
            search,
            _fetch(with_search=False),
            lambda p: f"{p.name} {p.brand or ''}",
        )

    def price_of(p: Product):
        own = _own_platform_price(p)
        return own.price if own else None

    if sort == "price_asc":
        products.sort(key=lambda p: (price_of(p) is None, price_of(p)))
    elif sort == "price_desc":
        products.sort(key=lambda p: (price_of(p) is None, -(price_of(p) or 0)))
    else:
        products.sort(key=lambda p: p.name)

    total = len(products)
    start = (page - 1) * page_size
    page_items = products[start : start + page_size]
    return ProductListResponse(
        count=total,
        page=page,
        page_size=page_size,
        results=[_to_product_out(p) for p in page_items],
    )


def _detail_visible(product: Product, user: User | None) -> bool:
    """Product-detail visibility (red-team F-03): the same public gate
    as list/compare (active + approved vendor or vendor-less), with two
    authenticated exceptions — an admin can inspect anything, and a
    vendor can always see their OWN product (e.g. while still pending).
    Everyone else gets a 404, so existence is not leaked."""
    if is_public(product):
        return True
    if user is None:
        return False
    if user.role == "admin":
        return True
    return (
        product.vendor is not None and product.vendor.user_id == user.id
    )


@router.get("/products/{product_id}", response_model=ProductDetailOut)
def product_detail(
    product_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    product = db.scalar(
        select(Product)
        .where(Product.id == product_id)
        .options(
            selectinload(Product.prices).selectinload(ProductPrice.platform),
            selectinload(Product.category),
            selectinload(Product.inventory),
            selectinload(Product.vendor),
        )
    )
    if product is None or not _detail_visible(product, current_user):
        raise not_found("Product not found")
    out = _to_product_out(product)
    compare = build_compare_out(product)
    return ProductDetailOut(**out.model_dump(), prices=compare.prices)


@router.get(
    "/products/{product_id}/price-history", response_model=list[PriceHistoryOut]
)
def product_price_history(
    product_id: uuid.UUID,
    platform: str | None = Query(
        default=None, description="Platform name; default: our own platform"
    ),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    """The product's price trail on one platform, newest first —
    every price the product has had, not just the current one."""
    product = db.scalar(
        select(Product)
        .where(Product.id == product_id)
        .options(selectinload(Product.vendor))
    )
    if product is None or not _detail_visible(product, current_user):
        raise not_found("Product not found")
    stmt = (
        select(ProductPriceHistory)
        .join(Platform, ProductPriceHistory.platform_id == Platform.id)
        .where(ProductPriceHistory.product_id == product_id)
        .options(selectinload(ProductPriceHistory.platform))
        .order_by(ProductPriceHistory.created_at.desc())
    )
    if platform:
        stmt = stmt.where(Platform.name.ilike(platform))
    else:
        stmt = stmt.where(Platform.is_external.is_(False))
    return [
        PriceHistoryOut(
            platform=row.platform.name,
            price=row.price,
            mrp=row.mrp,
            in_stock=row.in_stock,
            source=row.source,
            changed_at=row.created_at,
        )
        for row in db.scalars(stmt)
    ]


@router.get("/categories", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db)):
    # Storefront order (seed display_order), not alphabetical — the rail
    # leads with Dairy, Bread & Eggs like the Blinkit aisle order.
    return list(
        db.scalars(
            select(Category).order_by(Category.display_order, Category.name)
        )
    )
