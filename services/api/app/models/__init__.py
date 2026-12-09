"""Importing this package registers every model on Base.metadata."""

from .audit import AdminAuditLog
from .catalog import (
    Category,
    Inventory,
    Platform,
    Product,
    ProductPrice,
    ProductPriceHistory,
)
from .delivery import Delivery
from .jobs import PriceFetchJob
from .orders import (
    Cart,
    CartItem,
    Commission,
    Order,
    OrderItem,
    Payment,
    Refund,
    VendorSubOrder,
)
from .users import Favourite, User, UserAddress, Vendor

__all__ = [
    "User",
    "UserAddress",
    "Favourite",
    "Vendor",
    "Category",
    "Platform",
    "Product",
    "Inventory",
    "ProductPrice",
    "ProductPriceHistory",
    "Cart",
    "CartItem",
    "Order",
    "VendorSubOrder",
    "OrderItem",
    "Payment",
    "Commission",
    "Refund",
    "Delivery",
    "AdminAuditLog",
    "PriceFetchJob",
]
