"""Recommendation engine — a transparent, signal-weighted ranker.

This is deliberately NOT a trained ML model: it is a rules/signal
engine whose every input is a real row in this database, and whose
output carries the reason it ranked each product. The full write-up
(weights, signals, fallbacks) lives in docs/RECOMMENDATIONS.md.

Signals (each normalised to 0..1 per candidate set):
  popularity   total quantity ordered across ALL orders (order_items)
  savings      (highest - lowest in-stock platform price) / highest,
               from product_prices — how much the best deal saves
  category_affinity (authenticated) share of the user's ordered
               quantity that sits in the candidate's category
  vendor_affinity   (authenticated) share of the user's ordered
               quantity bought from the candidate's vendor
  co_purchase       (authenticated) how often the candidate appears in
               the same order as something the user has ordered
               ("frequently bought together", counted over all orders)

Weights:
  with order history:  category .30 · co-purchase .25 · vendor .15
                       popularity .15 · savings .15
  guest / no history:  popularity .55 · savings .45

Products already in the caller's cart are excluded (recommending what
is already in the cart is noise). The candidate pool is exactly the
marketplace pool: active products sold by an approved vendor with an
own-platform price.
"""

import uuid
from collections import Counter, defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.catalog import Product
from ..models.orders import Cart, CartItem, Order, OrderItem
from ..models.users import User
from ..routers.catalog import _marketplace_query, _to_product_out
from ..schemas.recommendations import RecommendationOut

WEIGHTS_PERSONAL = {
    "category": 0.30,
    "copurchase": 0.25,
    "vendor": 0.15,
    "popularity": 0.15,
    "savings": 0.15,
}
WEIGHTS_GUEST = {"popularity": 0.55, "savings": 0.45}

# Below this saving ratio a "Save X%" reason would be noise.
_SAVINGS_REASON_THRESHOLD = Decimal("0.10")


def _savings_ratio(product: Product) -> Decimal:
    prices = [p.price for p in product.prices if p.in_stock]
    if len(prices) < 2:
        return Decimal("0")
    highest = max(prices)
    if highest <= 0:
        return Decimal("0")
    return (highest - min(prices)) / highest


def build_recommendations(
    db: Session, user: User | None, limit: int
) -> tuple[bool, list[RecommendationOut]]:
    """Returns (personalized, ranked recommendations)."""
    products = [
        p
        for p in db.scalars(_marketplace_query()).unique()
        if p.vendor is not None and p.vendor.status == "approved"
    ]
    if not products:
        return False, []
    by_id = {p.id: p for p in products}

    # ---- global signals -------------------------------------------------
    qty_by_product: Counter[uuid.UUID] = Counter()
    order_product_sets: dict[uuid.UUID, set[uuid.UUID]] = defaultdict(set)
    for item in db.scalars(select(OrderItem)):
        qty_by_product[item.product_id] += item.qty
        order_product_sets[item.order_id].add(item.product_id)
    max_qty = max(qty_by_product.values(), default=0)

    # Co-purchase pair counts over every order (distinct products per
    # order, unordered pairs).
    pair_counts: Counter[tuple[uuid.UUID, uuid.UUID]] = Counter()
    for product_ids in order_product_sets.values():
        ids = sorted(product_ids, key=str)
        for i, a in enumerate(ids):
            for b in ids[i + 1 :]:
                pair_counts[(a, b)] += 1

    def pair_count(a: uuid.UUID, b: uuid.UUID) -> int:
        if a == b:
            return 0
        key = (a, b) if str(a) < str(b) else (b, a)
        return pair_counts.get(key, 0)

    # ---- the caller's own history + cart --------------------------------
    user_qty_by_product: Counter[uuid.UUID] = Counter()
    cart_product_ids: set[uuid.UUID] = set()
    if user is not None:
        user_items = db.scalars(
            select(OrderItem).join(Order, OrderItem.order_id == Order.id).where(
                Order.user_id == user.id
            )
        )
        for item in user_items:
            user_qty_by_product[item.product_id] += item.qty
        cart = db.scalar(select(Cart).where(Cart.user_id == user.id))
        if cart is not None:
            cart_product_ids = {
                row for row in db.scalars(
                    select(CartItem.product_id).where(CartItem.cart_id == cart.id)
                )
            }

    user_total = sum(user_qty_by_product.values())
    personalized = user is not None and user_total > 0

    user_qty_by_category: Counter[uuid.UUID | None] = Counter()
    user_qty_by_vendor: Counter[uuid.UUID | None] = Counter()
    # Anchor names for reasons: the user's most-ordered product overall,
    # per category, and the best co-purchase partner per candidate.
    for pid, qty in user_qty_by_product.items():
        product = by_id.get(pid)
        if product is None:
            # Ordered product no longer in the marketplace pool (e.g.
            # vendor un-approved since) — still counts for affinity via
            # a direct lookup.
            product = db.get(Product, pid)
        if product is not None:
            user_qty_by_category[product.category_id] += qty
            user_qty_by_vendor[product.vendor_id] += qty

    def name_of(pid: uuid.UUID | None) -> str | None:
        if pid is None:
            return None
        product = by_id.get(pid) or db.get(Product, pid)
        return product.name if product else None

    def top_anchor_in_category(category_id) -> str | None:
        best_pid, best_qty = None, 0
        for pid, qty in user_qty_by_product.items():
            product = by_id.get(pid) or db.get(Product, pid)
            if product is not None and product.category_id == category_id and qty > best_qty:
                best_pid, best_qty = pid, qty
        return name_of(best_pid)

    # Co-purchase raw score per candidate (before normalisation).
    copurchase_raw: dict[uuid.UUID, int] = {}
    copurchase_anchor: dict[uuid.UUID, uuid.UUID] = {}
    if personalized:
        for p in products:
            total = 0
            best_pid, best_pairs = None, 0
            for pid in user_qty_by_product:
                if pid == p.id:
                    continue
                pairs = pair_count(pid, p.id)
                total += pairs
                if pairs > best_pairs:
                    best_pid, best_pairs = pid, pairs
            copurchase_raw[p.id] = total
            if best_pid is not None:
                copurchase_anchor[p.id] = best_pid
    max_copurchase = max(copurchase_raw.values(), default=0)

    weights = WEIGHTS_PERSONAL if personalized else WEIGHTS_GUEST

    scored: list[RecommendationOut] = []
    for p in products:
        if p.id in cart_product_ids:
            continue
        popularity = (
            qty_by_product.get(p.id, 0) / max_qty if max_qty else 0.0
        )
        savings = float(_savings_ratio(p))
        category_aff = (
            user_qty_by_category.get(p.category_id, 0) / user_total
            if personalized and user_total
            else 0.0
        )
        vendor_aff = (
            user_qty_by_vendor.get(p.vendor_id, 0) / user_total
            if personalized and user_total
            else 0.0
        )
        copurchase = (
            copurchase_raw.get(p.id, 0) / max_copurchase
            if personalized and max_copurchase
            else 0.0
        )
        contributions = {
            "popularity": weights.get("popularity", 0.0) * popularity,
            "savings": weights.get("savings", 0.0) * savings,
            "category": weights.get("category", 0.0) * category_aff,
            "vendor": weights.get("vendor", 0.0) * vendor_aff,
            "copurchase": weights.get("copurchase", 0.0) * copurchase,
        }
        score = round(sum(contributions.values()), 4)

        # Reason = the strongest *explainable* signal for this product.
        reason = _reason(
            p,
            contributions,
            savings_ratio=_savings_ratio(p),
            category_anchor=(
                top_anchor_in_category(p.category_id) if personalized else None
            ),
            copurchase_anchor_name=name_of(copurchase_anchor.get(p.id)),
        )
        out = _to_product_out(p)
        scored.append(
            RecommendationOut(**out.model_dump(), score=score, reason=reason)
        )

    # Deterministic: score desc, name asc as the tiebreak.
    scored.sort(key=lambda r: (-r.score, r.name))
    return personalized, scored[:limit]


def _reason(
    product: Product,
    contributions: dict[str, float],
    *,
    savings_ratio: Decimal,
    category_anchor: str | None,
    copurchase_anchor_name: str | None,
) -> str:
    ranked = sorted(contributions.items(), key=lambda kv: -kv[1])
    top = ranked[0][0] if ranked else "popularity"
    if top == "copurchase" and copurchase_anchor_name:
        return f"Frequently bought with {copurchase_anchor_name}"
    if top == "category" and category_anchor:
        return f"Because you ordered {category_anchor}"
    if top == "vendor" and product.vendor is not None:
        return f"From {product.vendor.store_name} — a store you order from"
    if savings_ratio >= _SAVINGS_REASON_THRESHOLD:
        pct = int((savings_ratio * 100).to_integral_value(rounding="ROUND_HALF_UP"))
        return f"Save {pct}% vs the highest price"
    if product.category is not None:
        return f"Popular in {product.category.name}"
    return "Popular right now"
