# Explanation (Task 5)

> Written so every component can be explained out loud. Sections are filled in as the corresponding code lands.

1. **System overview & request lifecycle** — see `ARCHITECTURE.md`.
2. **Schema walkthrough** — see `db/ERD.md` and `db/schema.sql`. The three non-obvious tables: `product_prices` (one current price row per product per platform, with `fetched_at`), `vendor_sub_orders` (checkout split), `commissions` (settlement ledger).
3. **Auth & RBAC** — bcrypt password hashing; JWT with `sub` + `role` claims and expiry; role enforced by a FastAPI dependency on every protected route; vendor mutations additionally check that the product's `vendor_id` matches the caller (a cross-vendor edit returns 403); vendor approval is a server-side gate.
4. **Task 1 deep dive** — see `SCRAPER_APPROACH.md` (matching, freshness, anti-bot reality).
5. **Task 2 deep dive** — checkout validates stock, decrements inventory in one transaction, splits the order into one `vendor_sub_orders` row per vendor, computes `commission = subtotal × vendor.commission_rate / 100` and `payout = subtotal − commission`, and writes the matching `commissions` ledger row. Sub-orders always sum back to the parent order total.
6. **Error handling** — Pydantic validation on writes; standard error shape `{"detail": {"code": "...", "message": "..."}}`.
7. **Testing** — `services/api/tests/`: auth flow, compare lowest-price flag, order split/commission math.
8. **Deployment** — docker compose locally; hosted deployment documented in the README.
9. **Known limitations / next** — real payment gateway, licensed data feed, price history, scheduled refresh job.
