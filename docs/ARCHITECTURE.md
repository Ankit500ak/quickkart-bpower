# Architecture

> Living document — expanded as the build progresses. See `EXECUTION_PLAN.md` for the full plan.

## System shape

One monorepo, one backend, one database, one frontend:

- `apps/web` — Next.js 15 (App Router, TypeScript, Tailwind). All data comes from the API; no business logic lives in the frontend.
- `services/api` — FastAPI. Routers are thin; business logic lives in `app/services/`; persistence in `app/models/` (SQLAlchemy 2.0).
- `scraper/` — standalone data pipeline. Collectors sit behind a `BaseCollector` interface; the pipeline matches raw listings to canonical products and upserts rows into `product_prices`.
- PostgreSQL in Docker/production; SQLite fallback for quick local runs (same models).

## The one-product decision

Comparison items (Task 1) and marketplace listings (Task 2) are the **same** `products` rows:

- A product with `vendor_id = NULL` is a catalog/comparison item.
- A product with a vendor is also sold in the marketplace; its own-platform price lives in `product_prices` with `platform = QuickKart` and `source = 'vendor'`.
- `product_prices` holds one current row per (product, platform) with `price`, `mrp`, `in_stock` and `fetched_at` — the comparison query is a plain indexed lookup, and the UI's "last updated" comes straight from `fetched_at`.

## Request lifecycle

Browser → Next.js page → typed API client (`apps/web/src/lib/api.ts`, attaches JWT) → FastAPI router → service layer → SQLAlchemy → PostgreSQL. Auth is a JWT with a role claim; every protected route enforces role and resource ownership server-side via FastAPI dependencies.
