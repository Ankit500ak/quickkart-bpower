"""Safe product deletion, shared by the admin and vendor panels.

A bare ``db.delete(product)`` explodes on Postgres (HTTP 500) whenever
anything still references the product: order items are order history
and must never be cascade-deleted, while cart rows, favourites and
price-history rows point at the product with plain foreign keys. The
SQLite test database does not enforce foreign keys, which is how the
bare delete survived the suite while production (Postgres) rejected
it — found live on 10 Dec 2026 when two red-team probe products could
not be removed from the catalogue.

Rules:
- A product that appears in any order is refused with a clean 409 —
  the operator deactivates it instead (``is_active = false``), which
  hides it from the storefront while keeping order history intact.
- Otherwise the disposable references (cart items, favourites, price
  history) are removed first, then the product itself; prices and
  inventory follow via the ORM cascades on the Product relationships.
- Any residual integrity error is converted to the same 409, never a
  bare 500.
"""

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from ..core.errors import conflict
from ..models.catalog import Product, ProductPriceHistory
from ..models.orders import CartItem, OrderItem
from ..models.users import Favourite

_HAS_ORDERS_MSG = (
    "This product appears in existing orders and cannot be deleted. "
    "Deactivate it instead (is_active = false)."
)


def delete_product_safely(db, product: Product) -> None:
    """Delete ``product`` or raise a 409 ApiError. Flushes but does not
    commit — the caller keeps transaction ownership (audit logging)."""
    has_orders = db.scalar(
        select(OrderItem.id).where(OrderItem.product_id == product.id).limit(1)
    )
    if has_orders is not None:
        raise conflict(_HAS_ORDERS_MSG, code="product_has_orders")

    db.execute(delete(CartItem).where(CartItem.product_id == product.id))
    db.execute(delete(Favourite).where(Favourite.product_id == product.id))
    db.execute(
        delete(ProductPriceHistory).where(
            ProductPriceHistory.product_id == product.id
        )
    )
    db.delete(product)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise conflict(_HAS_ORDERS_MSG, code="product_has_orders")
