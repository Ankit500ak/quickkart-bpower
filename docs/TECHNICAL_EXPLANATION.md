# Technical explanation (Task 5)

QuickKart is **one product, not two**: a quick-commerce price
comparison engine (Blinkit / Zepto / QuickKart itself) and a
multi-vendor marketplace sharing one catalog, one FastAPI backend and
one database. The comparison side reads what the marketplace side
sells, which is why the brief's five tasks reinforce each other instead
of sitting side by side. This document is written to be interrogated:
every claim below names the file or mechanism that backs it.

## 1. Schema design

15 tables (`db/schema.sql`, SQLAlchemy models in
`services/api/app/models/`). Conventions: UUID primary keys,
`created_at`/`updated_at` timestamps, money as `numeric(10,2)`
(Decimal end-to-end — never float), status values as text + CHECK
constraints.

The design decisions that matter:

- **`products` is the canonical catalog; `product_prices` is one
  current price row per (product, platform)** with
  `UNIQUE(product_id, platform_id)`. A price is a *fact about a
  platform at a time*, so it carries `price`, `mrp`, `in_stock`,
  `delivery_eta_minutes` (the brief treats delivery time as part of
  the "price" in quick commerce, so the platform's promise is shown
  next to it), `image_url`, `source_url`, `source` and `fetched_at` —
  everything the UI needs to show *and* to label honestly. Price
  history would be a separate append-only table; the current-row
  table keeps the compare query a simple join.
- **The marketplace is a platform too.** `platforms` has a row for
  QuickKart itself (`is_external = false`), and a vendor product's
  selling price is a `product_prices` row on that platform with
  `vendor_id` set. Compare and checkout therefore read the same table
  the same way — there is no special-cased "own price" path.
- **Orders split at write time.** `orders` (customer, total, status) →
  `vendor_sub_orders` (one per vendor: subtotal, commission, payout) →
  `order_items` (line snapshots: name, unit price, qty — so later
  catalog edits never rewrite history). `commissions` is the
  settlement ledger: one row per sub-order, written in the same
  transaction, with `settled`/`settled_at` flipped by an admin action.
  Settlements are *read from the ledger*, never recomputed from
  orders, so the numbers an admin sees are the numbers that were
  charged.
- **`price_fetch_jobs`** audits every collector run (platform, status,
  found/matched counts, error). Blocked runs are rows too — freshness
  is a product feature, so its failures are data, not log lines.

## 2. Order splitting + commission math

Checkout (`services/api/app/routers/orders.py`) runs in **one
transaction**: validate every cart line against `inventory`
(sellability gate: product active, vendor approved, stock ≥ qty) →
decrement stock → create the order, sub-orders, items, commission rows
→ clear the cart. Any failure rolls the whole thing back; there is no
state where money moved but stock didn't.

Each vendor has a `commission_rate` (percent). For each sub-order:

```
commission = round(subtotal × rate / 100, 2)
payout     = subtotal − commission
```

**Worked example** — a ₹800 cart spanning two vendors:

| Vendor | Subtotal | Rate | Commission | Payout |
|---|---|---|---|---|
| Fresh Farms Daily | ₹500 | 10% | ₹50.00 | ₹450.00 |
| Daily Needs Store | ₹300 | 12% | ₹36.00 | ₹264.00 |
| **Order total** | **₹800** | | **₹86 kept by platform** | **₹714 to vendors** |

Invariants, all enforced by construction and covered by tests:
sub-order subtotals sum to the order total; commission + payout =
subtotal per sub-order; the admin settlements view sums the same
ledger, so its totals reconcile with the orders exactly
(`tests/test_admin.py` asserts a ₹175.00 gross / ₹20.34 commission /
₹154.66 payout case to the paisa). Payments are a separate `payments`
row (mock provider): card/UPI orders are payable online; cash-on-
delivery orders are rejected by the pay endpoint with
`409 cod_not_payable_online` — a COD order must never be "paid" twice.

## 3. Auth & RBAC

- Passwords: bcrypt hashes; login issues a JWT (`sub`, `role`, expiry).
- **Server-side enforcement is the only enforcement.** Every protected
  route depends on `require_role(...)`; the frontend hiding a button is
  cosmetic. Non-admin calls to `/api/v1/admin/*` return real 403s
  (tested for customer, vendor *and* anonymous callers).
- **Ownership checks on top of role checks:** a vendor can only mutate
  products whose `vendor_id` is their own — a cross-vendor edit is a
  403, not a 404 leak.
- **Approval is a state gate, not a flag on the user:** a vendor's
  products become visible/sellable only while `vendors.status =
  'approved'`. The gate is applied in the catalog query, the compare
  query and the cart validator alike, so a pending vendor (the seeded
  "Green Basket") cannot leak into search, comparison or checkout
  through any door (regression-tested — defect D-3).
- Known trade-off, stated plainly: the JWT lives in `localStorage`
  (XSS-exposed). For a take-home demo this keeps the client simple;
  production would move to httpOnly cookies + refresh rotation.

## 4. Data extraction (Task 1's hard part)

Design: `scraper/` collectors behind a small contract —
`fetch(query) → list[RawListing]`, with rate limiting, retry/backoff
and caching in `BaseCollector`. Transports are layered: a
`requests`-based fetcher (`HttpFetcher`) for JSON APIs and plain page
GETs — with next-page cursor pagination for search APIs — then a
headless-browser path for rendered pages, and a BeautifulSoup
fallback (schema.org microdata + DOM JSON-LD) when a page carries
products in markup instead of payloads. Two real payload shapes are
parsed:

- **Blinkit** server-renders its catalog into the page as
  `window.grofers.PRELOADED_STATE`; the parser brace-matches the object
  out of the HTML and walks the tree for product-shaped dicts.
- **Zepto** product pages carry schema.org JSON-LD; search pages
  stream a Next.js RSC payload. Both are parsed; the RSC stream is
  tried first on search pages.

**Matching** (`scraper/matching.py`) is deliberately conservative.
Names are normalised, the pack size is extracted as a fingerprint
(`500 ml`, `1 kg` → canonical value+unit), and a listing auto-matches
only when the fingerprint is **identical** and token similarity is
≥ 0.90 (`AUTO_MATCH`). A 1 L milk listing can therefore never
overwrite the 500 ml product's price. 0.75–0.90 (`REVIEW_MATCH`)
goes to a review bucket and is counted in the job row but never
written; below that, it's a new product.

**The Zepto milk case — a deliberate review, not a miss.** The
brief's own sample table lists Zepto's product as *"Amul Taaza
Milk — 500 ml"*, while the canonical catalog product is *"Amul Taaza
**Toned** Milk 500 ml"*. The pack-size fingerprints are identical
(500 ml), but the token sets differ by exactly one word — *Toned* —
so the similarity is 3/4 = **0.75**: below `AUTO_MATCH` (0.90), right
at the `REVIEW_MATCH` floor. The listing therefore lands in the
review bucket instead of being auto-written. That is the design
working as intended, not a matching failure: variant words (*Toned*
vs *Full Cream*) are real product discriminators, and the cost
asymmetry is one-directional — a wrong auto-match silently
overwrites a correct price everywhere, while a review item costs a
human one glance. Precision over recall, on purpose; the demo-mode
pipeline run shows this exact case in its output.

**Why the snapshot fallback exists:** both platforms actively block
automated access — from this build environment (US egress) Blinkit
returns a Cloudflare 403 geo-fence and Zepto an AWS WAF challenge, in
plain HTTP and in a real headless Chromium alike (full evidence:
`docs/DATA_SOURCES.md`). No circumvention is implemented. So the demo
serves **labelled snapshots** (`source = 'seed'/'scraper'`, real
`fetched_at`, SNAPSHOT badge in the UI) while the collector is
complete, tested on labelled synthetic payload reconstructions, and
produces genuine `source = 'live'` rows — with the platform's own
image and product-page URL — when run from an Indian connection
(`python -m scraper.pipeline --live <query>`). The honest label is
the feature: an evaluator can tell, per row, exactly how fresh and how
real a price is.

**Compare correctness details:** `is_lowest` is computed over
*in-stock* rows only, and computed **after** any platform filter is
applied — filtering to Zepto must not leave a "lowest" flag (or a
`lowest_price`) behind that refers to a hidden Blinkit row
(regression-tested — defect D-6).

## 5. Trade-offs

- **Current-row prices, not history.** Simpler compare queries and UI;
  the cost is no price-trend feature. The schema leaves room: history
  becomes an append-only sibling table fed by the same upsert path.
- **SQLite for tests/dev, Postgres in Docker.** One SQLAlchemy model
  set serves both; the CHECK constraints and generated columns used
  are portable across the two.
- **Mock payments.** The payment boundary is a single router function
  and a `payments` row with a provider reference, so Razorpay/Stripe
  drops in without touching order logic — but nothing about the demo
  should be read as real money movement.
- **Plain `<img>` for catalog images** instead of `next/image`:
  platform CDN hosts are arbitrary, and an `onError` fallback to the
  generated tile keeps cards intact when a CDN refuses hotlinking.

## 6. What would be built next

1. Scheduled collector runs from an India-region worker — the
   trigger already exists (`POST /api/v1/scraper/run`, admin-only;
   cron wiring in `docs/DATA_SOURCES.md`) — plus the review-queue UI
   for 0.75–0.90 matches.
2. Price-history table + "price dropped" signals on the compare page.
3. A real payment gateway behind the existing `payments` boundary and
   payout settlement via the vendor's `bank_ref`.
4. httpOnly-cookie auth with refresh rotation; Alembic migrations
   (the schema is currently created from models + `db/schema.sql`).
