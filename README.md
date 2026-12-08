# QuickKart Compare — Price Comparison + Multi-Vendor Marketplace

One platform that is **both** a quick-commerce price-comparison engine (Blinkit / Zepto / our own marketplace) **and** a multi-vendor marketplace, sharing a single catalog, one FastAPI backend, and one PostgreSQL database.

- **Task 1 — Price comparison:** search a grocery product and see per-platform prices, discounts, stock and last-updated time, with the lowest price highlighted.
- **Task 2 — Marketplace:** customers buy from multiple vendors in one cart; checkout splits the order per vendor and computes commission and payouts.
- **Task 3 — Backend & DB:** FastAPI + SQLAlchemy 2.0 + PostgreSQL, 11+ entities, JWT auth with server-side role enforcement.
- **Task 4 — Process:** incremental git history, `.env.example`, this README.
- **Task 5 — Explanation:** see `docs/EXPLANATION.md`.

## Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 15 (App Router), TypeScript, Tailwind CSS |
| Backend | FastAPI, SQLAlchemy 2.0, Pydantic |
| Database | PostgreSQL 16 (SQLite fallback for quick local dev) |
| Auth | JWT (role claim), bcrypt password hashing |
| Data pipeline | Python collectors behind a provider interface (`scraper/`) |

## Run locally

```bash
docker compose up --build        # Postgres + API (auto-migrates + seeds) + web
# API:  http://localhost:8000/docs
# Web:  http://localhost:3000
```

Without Docker (API only, SQLite fallback):

```bash
cd services/api
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m app.db.init_db         # create schema
python -m app.seed.seed_data     # load demo data
uvicorn app.main:app --reload
```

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

- **Prices in the demo are stored snapshots, not live scrapes.** Seed data (labelled `source = "seed"`, with the actual seed time as `fetched_at`) includes the sample products and prices from the assignment brief, plus common grocery staples. The UI always shows each price's fetch time.
- **No anti-bot circumvention is implemented.** Blinkit and Zepto actively block automated access. The ingestion layer (`scraper/`) sits behind a collector interface with rate limiting, retries and caching, and ships with a `DEMO_MODE` fixture path that exercises the full parse → match → store pipeline. In production, this interface is where a licensed or partner data feed would plug in. See `docs/SCRAPER_APPROACH.md`.
- **Payments are simulated.** Checkout records a payment row with a status; no real gateway is integrated. Settlement is demonstrated as a ledger calculation (subtotal − commission = payout), and all figures reconcile to the parent order.
- **AI usage (Task 4):** built with AI coding assistance. All code is reviewed and explainable by the author; design decisions are documented in `docs/EXPLANATION.md`.

## Repo map

```
apps/web/        Next.js frontend
services/api/    FastAPI backend (app/, tests/)
scraper/         data-collection pipeline (collectors, matching, fixtures)
db/              schema.sql + ER diagram
docs/            architecture, scraper approach, explanation
```
