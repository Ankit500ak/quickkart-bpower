"""Task 1 — price comparison endpoints (public).

Reads `product_prices` (one current row per product per platform) and
flags the lowest in-stock price per product.

Visibility rule (same gate as the marketplace): a product owned by a
vendor who is not APPROVED (pending / rejected) is not public yet, so it
never appears in comparison results. Vendor-less catalog items are
comparison-only and stay visible.
"""

import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..core.errors import bad_request, not_found
from ..core.search import (
    LIKE_ESCAPE,
    expand_search_terms,
    fuzzy_filter,
    like_pattern,
)
from ..db.base import get_db
from ..models.catalog import Category, Product, ProductPrice
from ..schemas.catalog import (
    CompareProductOut,
    CompareSearchResponse,
    PriceOut,
)

router = APIRouter(prefix="/compare", tags=["compare"])


def is_public(product: Product) -> bool:
    """Comparison visibility: active, and either vendor-less (catalog
    item) or owned by an approved vendor."""
    if not product.is_active:
        return False
    return product.vendor is None or product.vendor.status == "approved"


def build_compare_out(product: Product, platform_filter: str | None = None) -> CompareProductOut:
    # Apply the platform filter FIRST: the summary `lowest_price` and the
    # is_lowest flags describe the rows actually returned, so filtering to
    # one platform can never report another platform's price as "lowest".
    rows = [
        p
        for p in product.prices
        if not platform_filter or p.platform.name.lower() == platform_filter.lower()
    ]
    rows.sort(key=lambda p: p.price)
    # Lowest *available* price wins the highlight; out-of-stock rows are
    # shown but never flagged.
    in_stock_prices = [p.price for p in rows if p.in_stock]
    lowest = min(in_stock_prices) if in_stock_prices else None

    price_rows: list[PriceOut] = [
        PriceOut(
            platform=p.platform.name,
            platform_is_external=p.platform.is_external,
            price=p.price,
            mrp=p.mrp,
            discount_pct=p.discount_pct,
            in_stock=p.in_stock,
            delivery_eta_minutes=p.delivery_eta_minutes,
            source=p.source,
            image_url=p.image_url or product.image_url,
            source_url=p.source_url,
            fetched_at=p.fetched_at,
            is_lowest=bool(p.in_stock and lowest is not None and p.price == lowest),
        )
        for p in rows
    ]
    return CompareProductOut(
        product_id=product.id,
        name=product.name,
        brand=product.brand,
        image_url=product.image_url,
        quantity_label=product.quantity_label,
        category=product.category.name if product.category else None,
        category_slug=product.category.slug if product.category else None,
        prices=price_rows,
        lowest_price=lowest,
    )


def _product_query():
    return select(Product).options(
        selectinload(Product.prices).selectinload(ProductPrice.platform),
        selectinload(Product.category),
        selectinload(Product.vendor),
    )


def _apply_price_range(
    results: list[CompareProductOut],
    min_price: Decimal | None,
    max_price: Decimal | None,
) -> list[CompareProductOut]:
    """Price-range filter (brief: 'filter and sort by price'). The range
    applies to the product's lowest IN-STOCK price among the rows being
    shown (i.e. after the platform filter) — the same figure the UI
    headlines as 'Best'. Products with no in-stock price drop out
    whenever a bound is set."""
    if min_price is None and max_price is None:
        return results
    kept = []
    for r in results:
        if r.lowest_price is None:
            continue
        if min_price is not None and r.lowest_price < min_price:
            continue
        if max_price is not None and r.lowest_price > max_price:
            continue
        kept.append(r)
    return kept


def _check_range(min_price: Decimal | None, max_price: Decimal | None) -> None:
    if min_price is not None and max_price is not None and min_price > max_price:
        raise bad_request(
            "min_price cannot be greater than max_price",
            code="invalid_price_range",
        )


@router.get("/search", response_model=CompareSearchResponse)
def compare_search(
    q: str = Query(default="", description="Product name / brand search"),
    platform: str | None = Query(default=None),
    category: str | None = Query(default=None, description="Category slug"),
    sort: str = Query(default="name", pattern="^(name|price_asc|price_desc)$"),
    min_price: Decimal | None = Query(default=None, ge=0),
    max_price: Decimal | None = Query(default=None, ge=0),
    db: Session = Depends(get_db),
):
    _check_range(min_price, max_price)

    def _fetch(with_search: bool):
        stmt = _product_query().where(Product.is_active.is_(True))
        if with_search and q:
            condition = None
            for term in expand_search_terms(q):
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
        return [p for p in db.scalars(stmt).unique() if is_public(p)]

    products = _fetch(with_search=True)
    if q and not products:
        products = fuzzy_filter(
            q, _fetch(with_search=False), lambda p: f"{p.name} {p.brand or ''}"
        )

    results = [build_compare_out(p, platform_filter=platform) for p in products]
    # A comparison card with zero price rows carries no information —
    # the storefront list already requires a price row to surface a
    # product, so search does the same (e.g. an approved vendor's
    # not-yet-priced product must not render as an empty card). This
    # was previously applied only when a platform filter was set.
    results = [r for r in results if r.prices]
    results = _apply_price_range(results, min_price, max_price)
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
    if product is None or not is_public(product):
        raise not_found("Product not found")
    return build_compare_out(product)


@router.get("/lowest", response_model=CompareSearchResponse)
def lowest_board(
    category: str | None = Query(default=None, description="Category slug"),
    min_price: Decimal | None = Query(default=None, ge=0),
    max_price: Decimal | None = Query(default=None, ge=0),
    db: Session = Depends(get_db),
):
    """Best-price board: every product with its lowest price, cheapest first."""
    _check_range(min_price, max_price)
    stmt = _product_query().where(Product.is_active.is_(True))
    if category:
        stmt = stmt.join(Category, Product.category_id == Category.id).where(
            Category.slug == category
        )
    products = [p for p in db.scalars(stmt).unique() if is_public(p)]
    results = [build_compare_out(p) for p in products]
    results = [r for r in results if r.lowest_price is not None]
    results = _apply_price_range(results, min_price, max_price)
    results.sort(key=lambda r: r.lowest_price)
    return CompareSearchResponse(query="", count=len(results), results=results)
