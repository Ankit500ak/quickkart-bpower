# Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o| vendors : "has vendor profile"
    users ||--o| carts : "owns"
    users ||--o{ orders : "places"
    vendors ||--o{ products : "sells"
    categories ||--o{ products : "contains"
    categories ||--o{ categories : "parent of"
    products ||--o| inventory : "stocked as"
    products ||--o{ product_prices : "priced on"
    platforms ||--o{ product_prices : "quotes"
    platforms ||--o{ price_fetch_jobs : "fetched by"
    carts ||--o{ cart_items : "contains"
    products ||--o{ cart_items : "added as"
    orders ||--o{ vendor_sub_orders : "splits into"
    orders ||--o{ order_items : "contains"
    orders ||--o{ payments : "paid via"
    vendor_sub_orders ||--o{ order_items : "groups"
    vendors ||--o{ vendor_sub_orders : "fulfils"
    vendor_sub_orders ||--o| commissions : "settles via"
    vendors ||--o{ commissions : "earns"
```

## Why the non-obvious tables exist

- **product_prices** — price is a fact about a (product, platform) pair at a point in time, not a property of the product. Keeping it separate is what makes cross-platform comparison (and later, price history) possible. One current row per pair (`UNIQUE(product_id, platform_id)`), refreshed in place with a new `fetched_at`.
- **vendor_sub_orders** — a checkout can span vendors; each vendor fulfils, and is paid for, only their part. Commission and payout are computed per sub-order so the parts always reconcile to the parent `orders` row.
- **commissions** — the settlement ledger the admin reads; one row per sub-order, written at checkout, marked settled by admin.
- **price_fetch_jobs** — audit log of data-pipeline runs; backs the admin data-freshness view.
