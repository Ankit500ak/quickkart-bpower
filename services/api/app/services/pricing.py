"""Money math + catalog price lookups shared by cart, checkout and vendor
routes.

Money rules (stated once, used everywhere — see REVIEW probe 6):
- All money is Decimal, quantised to 2 places with ROUND_HALF_UP.
- Commission is computed PER SUB-ORDER (per vendor), never per item and
  never on the parent total, so the split always reconciles:
      commission = round(subtotal * rate / 100)
      payout     = subtotal - commission
      order.total == sum(subtotals)
      sum(commissions) + sum(payouts) == order.total
"""

from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.catalog import Platform, Product, ProductPrice

TWO_PLACES = Decimal("0.01")


def money(value: Decimal) -> Decimal:
    return Decimal(value).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def commission_for(subtotal: Decimal, rate_pct: Decimal) -> Decimal:
    """Commission for one vendor sub-order, rounded per sub-order."""
    return money(subtotal * rate_pct / Decimal("100"))


def delivery_fee_for(items_total: Decimal) -> Decimal:
    """The delivery fee for an order whose ITEMS total is given: the
    configured flat fee, waived at or above the free-delivery
    threshold. An empty/zero cart is never charged a fee. The fee is
    deliberately computed on the items total only — it is added to the
    order total afterwards and never enters commission math."""
    from ..core.config import settings

    items_total = money(items_total)
    if items_total <= 0:
        return Decimal("0.00")
    if items_total >= money(settings.free_delivery_threshold):
        return Decimal("0.00")
    return money(settings.delivery_fee_flat)


def own_platform(db: Session) -> Platform | None:
    """The marketplace's own platform row (QuickKart) — the non-external
    platform whose prices are the selling prices."""
    return db.scalar(select(Platform).where(Platform.is_external.is_(False)))


def own_platform_price(db: Session, product_id) -> ProductPrice | None:
    platform = own_platform(db)
    if platform is None:
        return None
    return db.scalar(
        select(ProductPrice).where(
            ProductPrice.product_id == product_id,
            ProductPrice.platform_id == platform.id,
        )
    )


def record_price_history(
    db: Session, price_row: ProductPrice, *, changed_by_user_id=None
) -> None:
    """Snapshot a price row's CURRENT values into the append-only
    history. Callers invoke this when a row is created and whenever
    its price/mrp actually changes — the current row keeps being the
    single source the storefront reads, the history keeps the trail.
    The row must be flushed first (its id is recorded)."""
    from ..models.catalog import ProductPriceHistory

    db.add(
        ProductPriceHistory(
            product_id=price_row.product_id,
            platform_id=price_row.platform_id,
            price_row_id=price_row.id,
            price=price_row.price,
            mrp=price_row.mrp,
            in_stock=price_row.in_stock,
            source=price_row.source,
            changed_by_user_id=changed_by_user_id,
        )
    )


def is_sellable(product: Product) -> bool:
    """A product can be bought only if it is active, belongs to an
    APPROVED vendor, and (checked separately) has an own-platform price.
    This is the server-side marketplace gate (REVIEW probe 7)."""
    return bool(
        product.is_active
        and product.vendor is not None
        and product.vendor.status == "approved"
    )
