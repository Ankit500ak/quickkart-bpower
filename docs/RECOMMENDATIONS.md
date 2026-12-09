# Recommendation engine

`GET /api/v1/recommendations?limit=10` (default 10, max 30) returns
marketplace products ranked by a **transparent, signal-weighted
recommendation engine**. It is deliberately *not* a trained machine
learning model: every input is a real row in this database, the
weights are fixed and documented below, and every returned item
carries a human-readable `reason` string explaining why it was
picked. The storefront renders that reason under each product in the
"Recommended for you" section (homepage + marketplace).

## Signals

Each signal is normalised to 0..1 across the candidate set:

| Signal | Source | Meaning |
|---|---|---|
| `popularity` | `order_items` (all orders) | total quantity ever ordered of the product, ÷ the best seller's quantity |
| `savings` | `product_prices` | (highest − lowest in-stock platform price) ÷ highest — how much the best deal saves vs the worst |
| `category_affinity` | caller's `order_items` | share of the caller's ordered quantity that sits in the candidate's category |
| `vendor_affinity` | caller's `order_items` | share of the caller's ordered quantity bought from the candidate's vendor |
| `co_purchase` | all orders | how often the candidate appears in the same order as something the caller has ordered ("frequently bought together"), ÷ the strongest candidate's count |

## Weights

| Caller | Weights |
|---|---|
| With order history (`personalized: true`) | category .30 · co-purchase .25 · vendor .15 · popularity .15 · savings .15 |
| Guest / no history (`personalized: true` is `false`) | popularity .55 · savings .45 |

The response's `personalized` flag states which ranking was used —
the UI copy changes with it, so a guest is never told picks came
"from your history" when they did not.

## Rules around the ranking

- **Candidate pool** = exactly the marketplace pool: active products
  sold by an *approved* vendor with an own-platform (QuickKart)
  price. Pending vendors' products are never recommended.
- **Cart exclusion**: products already in the caller's cart are
  removed before ranking — recommending what is already in the cart
  is noise.
- **Reason selection**: the reason names the strongest *explainable*
  signal for that product — "Because you ordered Amul Taaza Toned
  Milk" (category affinity, anchored on the caller's most-ordered
  product in that category), "Frequently bought with …"
  (co-purchase), "From … — a store you order from" (vendor affinity),
  "Save 21% vs the highest price" (savings ≥ 10%), otherwise
  "Popular in <category>".
- **Determinism**: score descending, product name ascending as the
  tiebreak — the same database state always yields the same list.
- Authentication is optional: a missing/invalid token means "guest",
  never a 401 — the endpoint personalises when it can and falls back
  when it cannot.

## Honest limits

With a 15-product seeded catalog and demo-scale order history the
signals are thin — co-purchase pairs only exist where orders actually
overlap. The engine is real (it reads live order/cart/price rows and
recomputes on every request, nothing is hard-coded), but it is a
rules/signal ranker, not a learned model; a production system would
add click/cart events, recency decay and offline evaluation on top
of the same signal structure.
