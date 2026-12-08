"""Task 1 — price comparison endpoints (public).

Reads `product_prices` (one current row per product per platform) and
flags the lowest in-stock price per product.
"""

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..core.errors import not_found
from ..db.base import get_db
from ..models.catalog import Category, Product, ProductPrice
from ..schemas.catalog import (
    CompareProductOut,
    CompareSearchResponse,
    PriceOut,
)

router = APIRouter(prefix="/compare", tags=["compare"])


def build_compare_out(product: Product, platform_filter: str | None = None) -> CompareProductOut:
    prices = sorted(product.prices, key=lambda p: p.price)
    # Lowest *available* price wins the highlight; out-of-stock rows are
    # shown but never flagged.
    in_stock_prices = [p.price for p in prices if p.in_stock]
    lowest = min(in_stock_prices) if in_stock_prices else None

    price_rows: list[PriceOut] = []
    for p in prices:
        if platform_filter and p.platform.name.lower() != platform_filter.lower():
            continue
        price_rows.append(
            PriceOut(
                platform=p.platform.name,
                platform_is_external=p.platform.is_external,
                price=p.price,
                mrp=p.mrp,
                discount_pct=p.discount_pct,
                in_stock=p.in_stock,
                source=p.source,
                fetched_at=p.fetched_at,
                is_lowest=bool(p.in_stock and lowest is not None and p.price == lowest),
            )
        )
    return CompareProductOut(
        product_id=product.id,
        name=product.name,
        brand=product.brand,
        image_url=product.image_url,
        quantity_label=product.quantity_label,
        category=product.category.name if product.category else None,
        prices=price_rows,
        lowest_price=lowest,
    )


def _product_query():
    return select(Product).options(
        selectinload(Product.prices).selectinload(ProductPrice.platform),
        selectinload(Product.category),
    )


@router.get("/search", response_model=CompareSearchResponse)
def compare_search(
    q: str = Query(default="", description="Product name / brand search"),
    platform: str | None = Query(default=None),
    category: str | None = Query(default=None, description="Category slug"),
    sort: str = Query(default="name", pattern="^(name|price_asc|price_desc)$"),
    db: Session = Depends(get_db),
):
    stmt = _product_query().where(Product.is_active.is_(True))
    if q:
        like = f"%{q}%"
        stmt = stmt.where(Product.name.ilike(like) | Product.brand.ilike(like))
    if category:
        stmt = stmt.join(Category, Product.category_id == Category.id).where(
            Category.slug == category
        )
    products = list(db.scalars(stmt).unique())

    results = [build_compare_out(p, platform_filter=platform) for p in products]
    if platform:
        results = [r for r in results if r.prices]
    if sort == "price_asc":
        results.sort(key=lambda r: (r.lowest_price is None, r.lowest_price))
    elif sort == "price_desc":
        results.sort(
            key=lambda r: (r.lowest_price is None, -(r.lowest_price or 0))
        )
    else:
        results.sort(key=lambda r: r.name)
    return CompareSearchResponse(query=q, count=len(results), results=results)


@router.get("/products/{product_id}", response_model=CompareProductOut)
def compare_product(product_id: uuid.UUID, db: Session = Depends(get_db)):
    product = db.scalar(_product_query().where(Product.id == product_id))
    if product is None:
        raise not_found("Product not found")
    return build_compare_out(product)


@router.get("/lowest", response_model=CompareSearchResponse)
def lowest_board(
    category: str | None = Query(default=None, description="Category slug"),
    db: Session = Depends(get_db),
):
    """Best-price board: every product with its lowest price, cheapest first."""
    stmt = _product_query().where(Product.is_active.is_(True))
    if category:
        stmt = stmt.join(Category, Product.category_id == Category.id).where(
            Category.slug == category
        )
    products = list(db.scalars(stmt).unique())
    results = [build_compare_out(p) for p in products]
    results = [r for r in results if r.lowest_price is not None]
    results.sort(key=lambda r: r.lowest_price)
    return CompareSearchResponse(query="", count=len(results), results=results)
