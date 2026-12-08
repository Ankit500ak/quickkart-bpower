# B-Power Industries — Take-Home Assignment: Execution Plan

**Candidate:** Ankit Pal — AI-Powered Full-Stack Developer / Product Builder
**Deadline:** 13 Dec 2026 (submission via Google Form: repo link + live link)
**Build window:** 9–13 Dec 2026 (~4 working days)
**Marks map:** Task 1 Price Comparison 35 · Task 2 Marketplace 30 · Task 3 Backend/DB 15 · Task 4 AI + GitHub 10 · Task 5 Explanation 10 = **100**

**Core idea — ONE product, not two projects.** A single platform ("QuickKart Compare" working name) that is *both* a quick-commerce price-comparison engine *and* a multi-vendor marketplace, sharing one catalog schema. The comparison module reads `product_prices` + `platforms`; the marketplace sells through `products` + `orders`. Same products, same database, same API — Tasks 1, 2 and 3 visibly reinforce each other, and the explanation doc (Task 5) tells one coherent story instead of two disconnected ones.

---

## 1. Monorepo architecture

```
bpower-assignment/                      ← GitHub repo root
├── README.md                           ← Task 4/5: overview, setup, architecture, demo links
├── docs/
│   ├── EXPLANATION.md                  ← Task 5: component-by-component explanation
│   ├── ARCHITECTURE.md                 ← diagrams (Mermaid), data flow, design decisions
│   └── SCRAPER_APPROACH.md             ← Task 1: honest data-collection design (see §5)
├── apps/
│   └── web/                            ← Next.js 15 (App Router, TypeScript, Tailwind)
│       ├── src/app/                    ← routes (see §4)
│       ├── src/components/
│       ├── src/lib/api.ts              ← typed API client (fetch wrapper, JWT attach)
│       └── .env.local.example
├── services/
│   └── api/                            ← FastAPI (Python 3.12)
│       ├── app/
│       │   ├── main.py                 ← app factory, router registration, CORS, error handlers
│       │   ├── core/                   ← config (pydantic-settings), security (JWT, hashing), deps
│       │   ├── db/                     ← SQLAlchemy 2.0 models, session, base
│       │   ├── models/                 ← one file per entity group
│       │   ├── schemas/                ← Pydantic request/response models (validation layer)
│       │   ├── routers/                ← auth, catalog, compare, cart, orders, vendor, admin, scraper
│       │   ├── services/               ← business logic (pricing, order split, commission)
│       │   └── seed/                   ← seed_data.py (vendors, products, platform prices)
│       ├── alembic/                    ← migrations
│       ├── tests/                      ← pytest: auth, compare ranking, order split, commission
│       ├── requirements.txt
│       └── .env.example
├── scraper/                            ← Task 1 data pipeline (standalone, runnable)
│   ├── collectors/
│   │   ├── base.py                     ← BaseCollector: rate limit, retry, cache interface
│   │   ├── blinkit.py                  ← Playwright collector skeleton (see §5)
│   │   └── zepto.py                    ← Playwright collector skeleton
│   ├── matching.py                     ← product matching: normalised name + quantity fingerprint
│   ├── pipeline.py                     ← collect → match → upsert into product_prices
│   ├── fixtures/                       ← captured sample payloads (used in DEMO_MODE)
│   └── README.md                       ← how to run, what is live vs simulated
├── db/
│   ├── schema.sql                      ← full DDL (also generated via Alembic, kept for review)
│   └── ERD.md                          ← Mermaid ER diagram
├── docker-compose.yml                  ← local: postgres + api + web (one-command dev)
└── .github/workflows/ci.yml            ← lint + pytest + web build on push (Task 4 polish)
```

**Stack (as prescribed by the brief):** Next.js 15 + TypeScript + Tailwind · FastAPI + SQLAlchemy 2.0 + Alembic · PostgreSQL (Supabase in prod, local Postgres in dev) · JWT auth (access token, role claim) · Playwright (scraper) · pytest.

---

## 2. Database schema (Task 3 — all 11 required entities)

Conventions: `id UUID PK default gen_random_uuid()`, `created_at/updated_at timestamptz` on all tables, money as `numeric(10,2)`, soft status enums as `text` + CHECK constraints (simpler than PG enums for a take-home).

| Table | Key columns | Relationships / notes |
|---|---|---|
| **users** | id, name, email UNIQUE, password_hash, role (`customer`/`vendor`/`admin`), phone, is_active | One users table + role column = RBAC (Task 3). Vendors are users with role=vendor + a row in `vendors`. |
| **vendors** | id, user_id FK→users UNIQUE, store_name, description, status (`pending`/`approved`/`rejected`), commission_rate numeric(5,2) default 10.00, bank_ref (settlement label, no real bank data) | Admin approves/rejects → Task 2 admin flow. `commission_rate` per vendor drives Task 2 bonus. |
| **categories** | id, name UNIQUE, slug UNIQUE, parent_id FK→categories NULL | Self-referencing for sub-categories (Dairy → Milk). |
| **platforms** | id, name UNIQUE (`Blinkit`, `Zepto`, `QuickKart` = own marketplace), base_url, is_external bool | External platforms feed comparison; own marketplace is also a "platform" so its live prices join the same comparison table — the unifying trick of the design. |
| **products** | id, vendor_id FK→vendors NULL (NULL = platform-only catalog item), category_id FK, name, brand, description, image_url, quantity_value numeric, quantity_unit (`ml`/`g`/`kg`/`pc`), is_active | Canonical product. `quantity_value+unit` = the matching fingerprint (see §5). Marketplace listings and comparison items are the same rows. |
| **inventory** | id, product_id FK→products UNIQUE, stock_qty int, low_stock_threshold int default 5, updated_at | 1:1 with marketplace products. Vendor edits stock; checkout decrements in a transaction. |
| **product_prices** | id, product_id FK, platform_id FK, price numeric(10,2), mrp numeric(10,2), discount_pct numeric(5,2) GENERATED from price/mrp, in_stock bool, source (`seed`/`scraper`/`vendor`), fetched_at timestamptz | **The Task 1 table.** UNIQUE(product_id, platform_id). `fetched_at` = the "last updated" shown in UI. Index on (product_id, price) for lowest-price queries. |
| **carts** | id, user_id FK→users UNIQUE, created_at | One active cart per customer. |
| **cart_items** | id, cart_id FK, product_id FK, qty int CHECK >0, UNIQUE(cart_id, product_id) | Price is read live from `product_prices` (own platform) at checkout, not stored — no stale-price bugs. |
| **orders** | id, user_id FK (customer), status (`placed`/`confirmed`/`shipped`/`delivered`/`cancelled`), total_amount, payment_status (`pending`/`paid`/`refunded`), address_snapshot jsonb, placed_at | Parent order. One checkout → one order → N vendor sub-orders (order splitting). |
| **order_items** | id, order_id FK, sub_order_id FK→vendor_sub_orders, product_id FK, qty, unit_price (frozen at purchase), line_total GENERATED | unit_price frozen here (unlike cart) — correct accounting practice, worth a line in EXPLANATION.md. |
| **vendor_sub_orders** | id, order_id FK, vendor_id FK, subtotal, commission_amount, vendor_payout, status | **Order splitting + settlement.** One row per vendor in the order; commission computed at checkout from `vendors.commission_rate`; `vendor_payout = subtotal − commission_amount`. |
| **payments** | id, order_id FK, method (`mock_card`/`mock_upi`/`cod`), amount, status (`initiated`/`success`/`failed`), provider_ref, paid_at | Mock gateway: a `/payments/mock-confirm` endpoint flips status — demonstrates the flow without a real PSP; stated honestly in README. |
| **commissions** | id, sub_order_id FK UNIQUE, vendor_id FK, rate_applied, gross_amount, commission_amount, payout_amount, settled bool, settled_at | Ledger view of vendor_sub_orders money — Admin "Settlements" page reads this. Kept as its own table because the brief lists Commissions as a required entity. |
| **price_fetch_jobs** | id, platform_id FK, status (`queued`/`running`/`done`/`failed`), items_found, items_matched, error text, started_at, finished_at | Scraper run audit log — backs the admin "Data Freshness" panel and the scheduled-refresh story. |

**Required-entity coverage check:** Users ✓ Vendors ✓ Products ✓ Categories ✓ Inventory ✓ Orders ✓ Order_Items ✓ Payments ✓ Commissions ✓ Product_Prices ✓ Platforms ✓ — 11/11, plus carts/sub-orders/jobs as supporting tables.

---

## 3. API endpoints (FastAPI, base `/api/v1`)

All non-public routes require `Authorization: Bearer <JWT>`; role enforced by dependency (`require_role`). Standard error shape: `{"detail": {"code": "...", "message": "..."}}`. Validation via Pydantic schemas on every write.

**Auth**
- `POST /auth/register` — customer or vendor (vendor creates `vendors` row with status=pending)
- `POST /auth/login` — returns JWT with role claim
- `GET /auth/me`

**Catalog (public)**
- `GET /products?search=&category=&sort=&page=` — marketplace + catalog listing
- `GET /products/{id}` — detail incl. inventory + all platform prices
- `GET /categories`

**Price compare (Task 1, public)**
- `GET /compare/search?q=amul+milk` — matched products with per-platform prices, lowest flagged
- `GET /compare/products/{id}` — full price table for one product, sorted by price, with `fetched_at` per row
- `GET /compare/lowest?category=` — best-price board per category (nice demo page)

**Cart & orders (customer)**
- `GET /cart` · `POST /cart/items` · `PATCH /cart/items/{id}` · `DELETE /cart/items/{id}`
- `POST /orders` — checkout: validates stock, splits by vendor, computes commission, creates payment (mock)
- `POST /orders/{id}/pay` — mock-confirm payment → order `paid`
- `GET /orders` (own history) · `GET /orders/{id}` (with sub-orders)

**Vendor** (role=vendor, approved only)
- `GET /vendor/profile` · `PATCH /vendor/profile`
- `POST /vendor/products` · `PATCH /vendor/products/{id}` · `DELETE /vendor/products/{id}` (also upserts own-platform `product_prices` + `inventory`)
- `GET /vendor/orders` — sub-orders containing their items
- `PATCH /vendor/sub-orders/{id}/status` — confirm/ship/deliver
- `GET /vendor/settlements` — their commissions/payouts

**Admin** (role=admin)
- `GET /admin/vendors?status=pending` · `POST /admin/vendors/{id}/approve` · `POST /admin/vendors/{id}/reject`
- `GET /admin/orders` · `GET /admin/products` · `DELETE /admin/products/{id}`
- `POST /admin/categories` · `PATCH /admin/categories/{id}`
- `GET /admin/settlements` — all commissions, mark settled: `POST /admin/commissions/{id}/settle`
- `GET /admin/fetch-jobs` — scraper run history / data freshness

**Scraper jobs**
- `POST /scraper/run` (admin) — triggers pipeline in DEMO or LIVE mode, writes `price_fetch_jobs`
- `GET /scraper/status` — last run per platform

**Docs:** FastAPI auto OpenAPI at `/docs` — linked from README (free Task 3 evidence).

---

## 4. Next.js routes

```
Public / shared
/                              ← landing: search hero → compare, featured categories, best-price board
/compare?q=                    ← Task 1 results: product cards, per-platform price rows,
                                 lowest price highlighted (green badge), discount %, stock,
                                 "updated 12 min ago" from fetched_at, sort (price ↑↓, discount), filter (platform, in-stock)
/compare/[productId]           ← full comparison table + price sources explained
/marketplace                   ← Task 2 customer listing (own-platform products), search + category filter + sort
/marketplace/[productId]       ← detail, qty picker, add to cart, "also compared at" strip (links the two modules)
/login  /register              ← register has Customer / Vendor toggle
Customer (role-guarded)
/cart                          ← items, qty edit, totals, checkout button
/checkout                      ← address form → place order → mock payment screen → success
/orders                        ← order history with per-vendor sub-order status
/orders/[id]
Vendor (role-guarded, approved vendors only)
/vendor                        ← dashboard: sales, payout pending, low-stock alerts
/vendor/products               ← table + add/edit/delete form (price + inventory inline)
/vendor/orders                 ← sub-orders, status update dropdown
/vendor/settlements            ← commission ledger: gross, commission, payout, settled?
Admin (role-guarded)
/admin                         ← overview counts + pending vendor approvals + fetch-job freshness
/admin/vendors                 ← approve / reject queue
/admin/products  /admin/categories
/admin/orders                  ← all orders + sub-orders
/admin/settlements             ← commission table, mark-settled action
```

**Demo accounts (seeded, in README):** `admin@demo.in` / `customer@demo.in` / `vendor@demo.in` (×2 vendors) — one shared demo password, stated in README. Reviewers must be able to walk every role in under 2 minutes; this is deliberate.

**Seed data:** 2 approved vendors (+1 pending, to demo the admin queue), 12+ marketplace products across 4 categories, and comparison prices for the brief's 5 sample products (Amul Milk 500ml ₹34/₹32, Tata Salt 1kg ₹28/₹26, Aashirvaad Atta 5kg ₹265/₹259, Fortune Oil 1L ₹145/₹149, Maggi 70g ₹14/₹15) plus ~10 more grocery staples, each priced on Blinkit + Zepto + own platform with staggered `fetched_at` timestamps.

---

## 5. Scraper / data-pipeline approach (Task 1 — honest by design)

Blinkit and Zepto actively block automated scraping (Cloudflare, dynamic rendering, location-gated catalogs). The plan does **not** pretend otherwise — it demonstrates the full engineering approach with a clear live/simulated boundary, which is what the brief actually asks for ("demonstrate a technically sound approach", "using permitted data sources", mock data allowed initially).

**Layer 1 — Seed/demo data (what the live demo runs on).**
`services/api/app/seed/` loads realistic catalog + price rows (sample data from the brief + staples). Every price row carries `source` and `fetched_at`, so the UI's freshness display works identically regardless of source.

**Layer 2 — Real collector skeleton (runnable code, `scraper/`).**
- `BaseCollector`: token-bucket rate limiter (configurable req/min), exponential-backoff retries, response cache (file cache keyed by URL+location, TTL 30 min), structured logging, and a `fetch → parse → RawListing` contract.
- `blinkit.py` / `zepto.py`: Playwright (headless Chromium) collectors that open the platform's public search page for a query, wait for rendered results, and extract name/price/mrp/image from the DOM into `RawListing`. Location pin-code is a config value. Code is complete and runnable against pages that permit it; against production Blinkit/Zepto it will typically hit their bot wall — that behaviour, and why (Cloudflare checks, session/location cookies, ToS), is documented in `docs/SCRAPER_APPROACH.md` rather than hidden.
- `DEMO_MODE`: pipeline can run end-to-end against captured sample payloads in `scraper/fixtures/` — proving the parse → match → upsert path works without needing live access during review.

**Layer 3 — Product matching (`scraper/matching.py`).**
- Normalise: lowercase, strip brand punctuation, collapse whitespace, standardise units (`500 ml`, `500ml`, `0.5 L` → 500 ml).
- Fingerprint: `(normalised_name_tokens, quantity_value, quantity_unit)` — "Amul Taaza Milk 500ml" and "Amul Milk 500 ml" match; 500ml vs 1L never match.
- Fuzzy fallback: token-set similarity ≥ 0.9 auto-match; 0.75–0.9 → logged as candidate for manual review; below → new product row. Match decisions logged per run.

**Layer 4 — Pipeline + scheduling design.**
`pipeline.py`: for each platform → collect listings → match to canonical products → upsert `product_prices` (price, mrp, in_stock, `fetched_at=now`, `source='scraper'`) → write `price_fetch_jobs` summary. Scheduling: designed as a cron/Celery-beat job every 30 min per platform (documented in SCRAPER_APPROACH.md with the compose service stubbed); in the demo it's triggered by `POST /scraper/run` and a CLI command — stated plainly as such.

**What runs live vs simulated (also stated in README):** matching, upsert, freshness tracking, admin freshness panel = **live code**. Price rows in the hosted demo = **seed data + fixture-driven pipeline runs**. Live scraping of production Blinkit/Zepto = **blocked by their anti-bot systems; collector code provided and explained**.

---

## 6. Day-wise schedule (9–13 Dec)

### Day 1 — Tue 9 Dec: Foundation + schema (protects Task 3)
- [ ] Repo init, monorepo layout, `docker-compose.yml` (Postgres + API + web hello-world)
- [ ] SQLAlchemy models for all tables (§2), Alembic first migration, `db/schema.sql` + ERD
- [ ] Auth: register/login/JWT/roles + `require_role` dependency; seed script with demo users
- [ ] Catalog + compare read endpoints (`/products`, `/compare/*`) returning seeded data
- **Milestone EOD:** API up, seeded, compare endpoints returning the brief's 5 sample products with both platform prices. Commits: `feat(db)`, `feat(auth)`, `feat(catalog)`.

### Day 2 — Wed 10 Dec: Task 1 frontend + scraper core (protects the 35-mark item)
- [ ] Web: layout, `/compare` search results UI (lowest-price highlight, discount, stock, updated-ago, sort/filter), `/compare/[id]`
- [ ] `scraper/`: BaseCollector (rate limit/retry/cache), matching.py + unit tests for normalisation/fingerprint, fixtures, pipeline in DEMO_MODE, `/scraper/run`
- [ ] Landing page `/` with search hero + best-price board
- **Milestone EOD:** Price comparison fully demoable end-to-end. Commits: `feat(web-compare)`, `feat(scraper)`, `test(matching)`.

### Day 3 — Thu 11 Dec: Marketplace core (Task 2)
- [ ] Cart endpoints + `/marketplace`, product detail, `/cart`, `/checkout` + mock payment
- [ ] Checkout transaction: stock validation/decrement, **vendor order splitting + commission calc** (`services/pricing.py`, `services/orders.py`) + pytest for split/commission math
- [ ] Vendor panel: product CRUD (with inventory + own-platform price), sub-order list + status update
- [ ] Order history pages (customer)
- **Milestone EOD:** Full buy flow works: customer buys from 2 vendors in one cart → 2 sub-orders → commissions visible. Commits: `feat(cart)`, `feat(orders)`, `feat(vendor)`, `test(orders)`.

### Day 4 — Fri 12 Dec: Admin, settlements, deploy (Tasks 2 bonus + 4)
- [ ] Admin panel: vendor approve/reject queue, products/categories, all orders, settlements + mark-settled, fetch-job freshness panel
- [ ] Vendor settlements page; pending-vendor demo state in seed
- [ ] **Deploy:** Supabase (Postgres) → Render (API, env vars, Alembic migrate + seed on boot) → Vercel (web, `NEXT_PUBLIC_API_URL`). Smoke-test all three demo logins on the live URLs
- [ ] README (setup, architecture summary, demo accounts, live links, live-vs-simulated note), `docs/EXPLANATION.md` full draft, CI workflow green
- **Milestone EOD:** Live URL works for all roles; docs written. Commits: `feat(admin)`, `docs(readme)`, `chore(deploy)`.

### Day 5 — Sat 13 Dec: Polish + submit (deadline day — no new features after 12:00)
- [ ] Morning: end-to-end pass on the *deployed* app (register→approve→list→compare→buy→settle), fix only blockers
- [ ] Screenshots for README, final EXPLANATION.md pass (read it as the examiner), repo tidy (no `.env`, no junk files)
- [ ] **Submit Google Form before evening:** repo URL + live URL + demo credentials note
- **Milestone:** Submitted with ≥6 hours to spare.

### Cut-line (if time runs short — drop in this order, protect marks)
1. **Drop first:** best-price board on landing, price-history anything, Playwright live-mode polish (fixtures path stays), CI workflow.
2. **Drop second:** category sub-tree (flat categories), vendor dashboard charts (plain numbers), image polish (placeholder images).
3. **Never drop:** compare UI completeness (35), checkout with order split + commission (30 + bonus), auth/RBAC (15), README + EXPLANATION (10 + 10), deployment (a dead live-link sinks every task).
4. **If a full day is lost:** marketplace admin categories page becomes read-only list; settlements still computed and shown (read-only) — the *math* is the bonus, not the buttons.

---

## 7. Task 4 & 5 assets

**Commit strategy:** small, conventional, one logical change each (`feat:`, `fix:`, `test:`, `docs:`, `chore:`), ~4–8 per day, never "final code dump". Branch `main` only (take-home), PR-style discipline not needed. `.env.example` for both apps; real secrets only in host env settings.

**README.md outline:**
1. What this is (one paragraph: comparison + marketplace, one catalog)
2. Live demo links + demo accounts table
3. Screenshots (compare page, checkout split view, admin settlements)
4. Architecture (monorepo map + Mermaid diagram) and stack table
5. Run locally: `docker compose up` → seed → URLs
6. Data honesty note: what is live vs simulated in the price pipeline (→ SCRAPER_APPROACH.md)
7. Key design decisions (one users table + roles; price read live in cart but frozen in order_items; sub-order splitting)

**docs/EXPLANATION.md outline (Task 5 — written so Ankit can speak to every line):**
1. System overview & request lifecycle (browser → Next.js → FastAPI → Postgres)
2. Schema walkthrough: why each table exists, the 3 non-obvious ones (product_prices, vendor_sub_orders, commissions)
3. Auth & RBAC: JWT flow, role dependency, vendor approval gate
4. Task 1 deep dive: matching algorithm, freshness model, scraper layers, anti-bot reality + permitted-source stance
5. Task 2 deep dive: checkout transaction, order splitting algorithm, commission math with a worked example (₹34 milk + ₹265 atta from 2 vendors → subtotals, 10% commission, payouts)
6. Error handling & validation: Pydantic, stock race guard (row lock / atomic decrement), standard error shape
7. Testing: what the pytest suite covers and why those cases (split math, matching, auth roles)
8. Deployment topology + env management
9. Known limitations & what I'd build next (real PSP, Celery scheduler, price history, image CDN)

---

## Pre-build checklist (before Day 1 coding)

- [ ] GitHub repo created (public), Vercel + Render + Supabase accounts ready
- [ ] This plan committed as the repo's first commit: `docs: add execution plan`
- [ ] Google Form fields checked once (repo link? live link? both?) so Day 5 has no surprises
