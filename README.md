# QuickKart Compare — Price Comparison + Multi-Vendor Marketplace

One platform that is **both** a quick-commerce price-comparison engine (Blinkit / Zepto / our own marketplace) **and** a multi-vendor marketplace, sharing a single catalog, one FastAPI backend, and one PostgreSQL database.

- **Task 1 — Price comparison:** search a grocery product and see per-platform prices, discounts, stock, delivery ETA and last-updated time, with the lowest in-stock price highlighted and a min/max price filter. Every price row is badged **LIVE** or **SNAPSHOT** with a source link (see the data-honesty note below), and every product renders a real illustration.
- **Task 2 — Marketplace:** customers buy from multiple vendors in one cart; checkout splits the order per vendor and computes commission and payouts. Vendors see and fulfil their own orders (`/vendor/orders`); an **admin panel** (`/admin`) handles vendor approvals, commission settlements, all orders, and product/category management.
- **Task 3 — Backend & DB:** FastAPI + SQLAlchemy 2.0 + PostgreSQL, 15 tables, JWT auth with server-side role enforcement (real 403s, vendor ownership checks, approval gate).
- **Task 4 — Process:** incremental git history, `.env.example`, this README.
- **Task 5 — Explanation:** see `docs/TECHNICAL_EXPLANATION.md`.

## Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 15 (App Router), TypeScript, Tailwind CSS |
| Backend | FastAPI, SQLAlchemy 2.0, Pydantic |
| Database | PostgreSQL 16 (SQLite fallback for quick local dev) |
| Auth | JWT (role claim), bcrypt password hashing |
| Data pipeline | Python collectors behind a provider interface (`scraper/`): `requests` fetcher with pagination, structured-payload parsers, BeautifulSoup fallback; refresh trigger `POST /api/v1/scraper/run` |

## Run locally

```bash
docker compose up --build        # Postgres + API (creates schema from models + seeds; no migration framework) + web
# API:  http://localhost:8000/docs
# Web:  http://localhost:3000
```

Without Docker (SQLite fallback):

```bash
cd services/api
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m app.db.init_db         # create schema
python -m app.seed.seed_data     # load demo data
uvicorn app.main:app --reload    # API on :8000

cd apps/web
npm install
npm run dev                      # web on :3000 (NEXT_PUBLIC_API_URL defaults to localhost:8000)
```

Tests: `cd services/api && python -m pytest tests/ -q` — 72 tests
(auth/RBAC, compare correctness incl. price-range filter and delivery
ETA, order-split + commission math, vendor orders, admin order /
product / category management, product images, collector transports
and parsers, pipeline upserts, `/scraper/run`).

## Demo accounts (seeded)

One shared password for all demo accounts: **`demo1234`**

| Role | Email | Notes |
|---|---|---|
| Admin | `admin@demo.in` | approves vendors, sees settlements |
| Customer | `customer@demo.in` | browses, compares, buys |
| Vendor (approved) | `vendor@demo.in` | "Fresh Farms Daily", 10% commission |
| Vendor (approved) | `vendor2@demo.in` | "Daily Needs Store", 12% commission |
| Vendor (pending) | `vendor3@demo.in` | "Green Basket" — waiting in the admin approval queue |

## What's real, what's simulated (data honesty note)

- **Prices in the demo are stored snapshots, not live scrapes.** Seed data (labelled `source = "seed"`, with the actual seed time as `fetched_at`) includes the sample products and prices from the assignment brief, plus common grocery staples. The UI badges every row **SNAPSHOT** (or **LIVE** when a row genuinely came from a collector run) and shows its fetch time.
- **No anti-bot circumvention is implemented.** From this build environment Blinkit returns a Cloudflare 403 geo-fence and Zepto an AWS WAF challenge. The collectors (`scraper/`) parse the platforms' real payload shapes (Blinkit `PRELOADED_STATE`, Zepto JSON-LD / RSC stream), match listings conservatively, and upsert into `product_prices` — producing genuine `source = "live"` rows, with the platform's own image and product-page URL, when run from an Indian connection (`python -m scraper.pipeline --live milk`). Full evidence and per-platform detail: `docs/DATA_SOURCES.md`.
- **Payments are simulated.** Checkout records a payment row with a status; no real gateway is integrated. Settlement is demonstrated as a ledger calculation (subtotal − commission = payout), and all figures reconcile to the parent order.
- **AI usage (Task 4):** built with AI coding assistance. All code is reviewed and explainable by the author; design decisions are documented in `docs/TECHNICAL_EXPLANATION.md`.

## Repo map

```
apps/web/        Next.js frontend (compare, marketplace, vendor + admin panels)
services/api/    FastAPI backend (app/, tests/)
scraper/         data-collection pipeline (collectors, matching, store, fixtures)
db/              schema.sql + ER diagram
docs/            architecture, data sources, technical explanation (Task 5)
```
