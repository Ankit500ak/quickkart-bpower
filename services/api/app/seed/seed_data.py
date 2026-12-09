"""Seed demo data: platforms, categories, demo accounts, vendors,
products, inventory and price snapshots.

Data honesty (see README): prices are *snapshots* loaded by this script —
`source` says where each row came from and `fetched_at` is the actual time
this script ran. Nothing here pretends to be a live scrape.

Includes the assignment brief's five sample products at the brief's exact
prices (Amul Milk 500ml 34/32, Tata Salt 1kg 28/26, Aashirvaad Atta 5kg
265/259, Fortune Oil 1L 145/149, Maggi 70g 14/15 on Blinkit/Zepto), plus
staples, our own marketplace (QuickKart) as a third platform, two approved
vendors, and one pending vendor for the admin approval demo.

Usage:
    python -m app.db.init_db && python -m app.seed.seed_data
"""

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.config import settings
from ..core.security import hash_password
from ..db.base import SessionLocal
from ..models.catalog import Category, Inventory, Platform, Product, ProductPrice
from ..models.jobs import PriceFetchJob
from ..models.users import User, Vendor
from ..services.pricing import record_price_history

DEMO_PASSWORD = "demo1234"

# Typical delivery promise per platform, in minutes — the platforms'
# own advertised ballparks (Blinkit ~10, Zepto ~8, our own marketplace
# ~15). Stored per price row because the brief treats delivery time as
# part of the "price"; like the prices, these are snapshot values from
# seed time, not live measurements.
PLATFORM_ETA_MINUTES = {"Blinkit": 10, "Zepto": 8, "QuickKart": 15}

# (name, brand, category_slug, qty_value, unit, vendor_key, stock,
#  {platform: (price, mrp, in_stock)})
PRODUCTS = [
    # --- The brief's five sample products, at the brief's exact prices ---
    ("Amul Taaza Toned Milk", "Amul", "dairy-bread-eggs", 500, "ml", "fresh", 50,
     {"Blinkit": (34, 38, True), "Zepto": (32, 38, True), "QuickKart": (33, 38, True)}),
    ("Tata Salt", "Tata", "masala-oil-more", 1000, "g", "daily", 100,
     {"Blinkit": (28, 30, True), "Zepto": (26, 30, True), "QuickKart": (27, 30, True)}),
    ("Aashirvaad Shudh Chakki Atta", "Aashirvaad", "atta-rice-dal", 5000, "g", "daily", 40,
     {"Blinkit": (265, 299, True), "Zepto": (259, 299, True), "QuickKart": (262, 299, True)}),
    ("Fortune Sun Lite Sunflower Oil", "Fortune", "masala-oil-more", 1000, "ml", "daily", 60,
     {"Blinkit": (145, 160, True), "Zepto": (149, 160, True), "QuickKart": (142, 160, True)}),
    ("Maggi Masala Noodles", "Maggi", "snacks-instant-food", 70, "g", "daily", 200,
     {"Blinkit": (14, 14, True), "Zepto": (15, 15, True), "QuickKart": (14, 14, True)}),
    # --- Additional staples ---
    ("Amul Curd", "Amul", "dairy-bread-eggs", 400, "g", "fresh", 40,
     {"Blinkit": (35, 40, True), "Zepto": (33, 40, True), "QuickKart": (34, 40, True)}),
    ("Amul Butter", "Amul", "dairy-bread-eggs", 100, "g", "fresh", 35,
     {"Blinkit": (58, 62, True), "Zepto": (56, 62, True), "QuickKart": (57, 62, True)}),
    ("Farm Eggs", "Farm Fresh", "dairy-bread-eggs", 12, "pc", "fresh", 30,
     {"Blinkit": (84, 96, True), "Zepto": (90, 96, False), "QuickKart": (86, 96, True)}),
    ("India Gate Basmati Rice", "India Gate", "atta-rice-dal", 1000, "g", "daily", 45,
     {"Blinkit": (145, 175, True), "Zepto": (139, 175, True), "QuickKart": (142, 175, True)}),
    ("Tata Sampann Toor Dal", "Tata Sampann", "atta-rice-dal", 1000, "g", "daily", 55,
     {"Blinkit": (165, 189, True), "Zepto": (159, 189, True), "QuickKart": (162, 189, True)}),
    ("Madhur Sugar", "Madhur", "masala-oil-more", 1000, "g", "daily", 80,
     {"Blinkit": (45, 50, True), "Zepto": (44, 50, True), "QuickKart": (45, 50, True)}),
    ("Onion", "Local", "fruits-vegetables", 1000, "g", "fresh", 70,
     {"Blinkit": (32, 40, True), "Zepto": (29, 40, True), "QuickKart": (30, 40, True)}),
    ("Potato", "Local", "fruits-vegetables", 1000, "g", "fresh", 90,
     {"Blinkit": (28, 35, True), "Zepto": (30, 35, True), "QuickKart": (27, 35, True)}),
    ("Robusta Banana", "Local", "fruits-vegetables", 6, "pc", "fresh", 25,
     {"Blinkit": (48, 60, True), "Zepto": (45, 60, True), "QuickKart": (46, 60, True)}),
    ("Nescafe Classic Instant Coffee", "Nescafe", "masala-oil-more", 45, "g", "daily", 65,
     {"Blinkit": (145, 160, True), "Zepto": (140, 160, True), "QuickKart": (143, 160, True)}),
]

# Pending vendor's products: exist in the catalog but carry no prices and
# are not sellable until an admin approves the vendor.
PENDING_PRODUCTS = [
    ("Tomato", "Local", "fruits-vegetables", 500, "g", 20),
    ("Spinach", "Local", "fruits-vegetables", 250, "g", 15),
]

# Real product photographs shipped with the web app
# (apps/web/public/products/). Provenance: discovered through a
# search-engine image index and downloaded from the retailer CDN that
# hosts the packshot (Zepto's own CDN for Tata Sampann Toor Dal,
# Swiggy Instamart's CDN for Amul Curd, BigBasket's bbassets for
# Madhur Sugar and Robusta Banana, Amazon's media CDN and smaller
# retailer CDNs for the rest) — per-product source URLs and timings
# are recorded in docs/DATA_SOURCES.md ("Product images" section).
# Blinkit's own CDN (cdn.grofers.com) is Cloudflare-walled from this
# build environment, so no Blinkit-hosted file could be downloaded
# directly; the same packshots are mirrored on the CDNs above.
# The locally drawn pack illustrations (<slug>.svg, generated by
# apps/web/scripts/generate_product_images.py) remain in the same
# folder as the tile fallback. These are product-level visuals only:
# prices stay exactly what their `source` label says (seed/vendor
# snapshots) — a fetched photo never upgrades a price to "live".
# A live collector run writes the platform's own image onto the price
# row, which then wins over this product-level image in API responses.
PRODUCT_IMAGES = {
    "Amul Taaza Toned Milk": "/products/amul-taaza-toned-milk.jpg",
    "Tata Salt": "/products/tata-salt.jpg",
    "Aashirvaad Shudh Chakki Atta": "/products/aashirvaad-atta.jpg",
    "Fortune Sun Lite Sunflower Oil": "/products/fortune-sunflower-oil.jpg",
    "Maggi Masala Noodles": "/products/maggi-masala-noodles.jpg",
    "Amul Curd": "/products/amul-curd.png",
    "Amul Butter": "/products/amul-butter.jpg",
    "Farm Eggs": "/products/farm-eggs.jpg",
    "India Gate Basmati Rice": "/products/india-gate-basmati-rice.jpg",
    "Tata Sampann Toor Dal": "/products/tata-sampann-toor-dal.jpg",
    "Madhur Sugar": "/products/madhur-sugar.png",
    "Onion": "/products/onion.jpg",
    "Potato": "/products/potato.jpg",
    "Robusta Banana": "/products/robusta-banana.jpg",
    "Nescafe Classic Instant Coffee": "/products/nescafe-classic-coffee.jpg",
    "Tomato": "/products/tomato.jpg",
    "Spinach": "/products/spinach.jpg",
}

# Blinkit-style aisle set, in storefront display order (the list index
# becomes Category.display_order, which the public /categories listing
# sorts by). Every seeded product sits in exactly one of these.
CATEGORIES = [
    ("Dairy, Bread & Eggs", "dairy-bread-eggs"),
    ("Fruits & Vegetables", "fruits-vegetables"),
    ("Atta, Rice & Dal", "atta-rice-dal"),
    ("Masala, Oil & More", "masala-oil-more"),
    ("Snacks & Instant Food", "snacks-instant-food"),
]


def _make_user(db: Session, name: str, email: str, role: str) -> User:
    user = User(
        name=name,
        email=email,
        password_hash=hash_password(DEMO_PASSWORD),
        role=role,
    )
    db.add(user)
    db.flush()
    return user


# Delivery partners seeded with the demo data (gap #1). The same
# addresses must be in app/core/demo.py's DEMO_USER_EMAILS.
DELIVERY_PARTNERS = [
    ("Ravi Rider", "rider@demo.in", "9811001101"),
    ("Sana Rider", "rider2@demo.in", "9811001102"),
]

# Store addresses used both by the fresh seed and by the backfill
# for databases seeded before vendor addresses existed (gap #7).
VENDOR_ADDRESSES = {
    "Fresh Farms Daily": (
        "Shop 12, Green Park Market, Sector 45",
        "Gurugram",
        "122003",
        "06AAKCF1234A1Z5",
        "10012043001234",
    ),
    "Daily Needs Store": (
        "44, Sadar Bazaar Road, Sector 12",
        "Gurugram",
        "122001",
        "06BBNCD5678B2Z6",
        "10019022009876",
    ),
    "Green Basket": (
        "Plot 7, Sabzi Mandi Lane, Sector 29",
        "Gurugram",
        "122002",
        None,
        None,
    ),
}


def _make_partners(db: Session) -> None:
    for name, email, phone in DELIVERY_PARTNERS:
        if db.scalar(select(User).where(User.email == email)) is None:
            user = _make_user(db, name, email, "delivery")
            user.phone = phone


def _backfill_demo_extras(db: Session) -> None:
    """Idempotent top-up for databases seeded BEFORE the gaps build:
    adds the delivery partners and fills vendor store addresses /
    statutory ids that are still empty. Runs inside seed() when the
    main seed is skipped, so a redeploy of an existing deployment
    gains the new demo surface without a reseed."""
    _make_partners(db)
    for store_name, (line, city, pincode, gstin, fssai) in VENDOR_ADDRESSES.items():
        vendor = db.scalar(select(Vendor).where(Vendor.store_name == store_name))
        if vendor is None:
            continue
        if vendor.address_line is None:
            vendor.address_line = line
            vendor.city = city
            vendor.pincode = pincode
        if vendor.gstin is None and gstin:
            vendor.gstin = gstin
        if vendor.fssai_licence is None and fssai:
            vendor.fssai_licence = fssai
    db.commit()


def seed(db: Session) -> dict:
    if db.scalar(select(User).where(User.email == "admin@demo.in")):
        _backfill_demo_extras(db)
        return {"skipped": True}

    now = datetime.now(timezone.utc)

    platforms = {
        "Blinkit": Platform(name="Blinkit", base_url="https://www.blinkit.com", is_external=True),
        "Zepto": Platform(name="Zepto", base_url="https://www.zepto.com", is_external=True),
        "QuickKart": Platform(name="QuickKart", base_url=None, is_external=False),
    }
    db.add_all(platforms.values())

    categories = {
        slug: Category(name=name, slug=slug, display_order=index)
        for index, (name, slug) in enumerate(CATEGORIES)
    }
    db.add_all(categories.values())

    _make_user(db, "Demo Admin", "admin@demo.in", "admin")
    _make_user(db, "Demo Customer", "customer@demo.in", "customer")
    _make_partners(db)

    vendor_users = {
        "fresh": _make_user(db, "Fresh Farms Owner", "vendor@demo.in", "vendor"),
        "daily": _make_user(db, "Daily Needs Owner", "vendor2@demo.in", "vendor"),
        "green": _make_user(db, "Green Basket Owner", "vendor3@demo.in", "vendor"),
    }
    vendors = {
        "fresh": Vendor(
            user_id=vendor_users["fresh"].id, store_name="Fresh Farms Daily",
            description="Dairy, eggs and fresh produce.", status="approved",
            commission_rate=Decimal("10.00"), bank_ref="demo-settlement-fresh",
            address_line="Shop 12, Green Park Market, Sector 45",
            city="Gurugram", pincode="122003",
            gstin="06AAKCF1234A1Z5", fssai_licence="10012043001234",
        ),
        "daily": Vendor(
            user_id=vendor_users["daily"].id, store_name="Daily Needs Store",
            description="Staples, oils and household groceries.", status="approved",
            commission_rate=Decimal("12.00"), bank_ref="demo-settlement-daily",
            address_line="44, Sadar Bazaar Road, Sector 12",
            city="Gurugram", pincode="122001",
            gstin="06BBNCD5678B2Z6", fssai_licence="10019022009876",
        ),
        "green": Vendor(
            user_id=vendor_users["green"].id, store_name="Green Basket",
            description="Vegetables — awaiting approval.", status="pending",
            commission_rate=Decimal("10.00"), bank_ref="demo-settlement-green",
            address_line="Plot 7, Sabzi Mandi Lane, Sector 29",
            city="Gurugram", pincode="122002",
        ),
    }
    db.add_all(vendors.values())
    db.flush()

    price_count = 0
    for name, brand, cat_slug, qty, unit, vendor_key, stock, prices in PRODUCTS:
        product = Product(
            vendor_id=vendors[vendor_key].id,
            category_id=categories[cat_slug].id,
            name=name,
            brand=brand,
            image_url=PRODUCT_IMAGES[name],
            quantity_value=Decimal(qty),
            quantity_unit=unit,
        )
        db.add(product)
        db.flush()
        db.add(Inventory(product_id=product.id, stock_qty=stock))
        for platform_name, (price, mrp, in_stock) in prices.items():
            price_row = ProductPrice(
                product_id=product.id,
                platform_id=platforms[platform_name].id,
                price=Decimal(price),
                mrp=Decimal(mrp),
                in_stock=in_stock,
                delivery_eta_minutes=PLATFORM_ETA_MINUTES[platform_name],
                source="vendor" if platform_name == "QuickKart" else "seed",
                fetched_at=now,
            )
            db.add(price_row)
            db.flush()
            # The seed price is the first entry of the price history.
            record_price_history(db, price_row)
            price_count += 1

    for name, brand, cat_slug, qty, unit, stock in PENDING_PRODUCTS:
        product = Product(
            vendor_id=vendors["green"].id,
            category_id=categories[cat_slug].id,
            name=name,
            brand=brand,
            image_url=PRODUCT_IMAGES[name],
            quantity_value=Decimal(qty),
            quantity_unit=unit,
        )
        db.add(product)
        db.flush()
        db.add(Inventory(product_id=product.id, stock_qty=stock))

    # Audit rows for this seed load (the ingestion event the demo runs on).
    for platform_name in ("Blinkit", "Zepto"):
        db.add(
            PriceFetchJob(
                platform_id=platforms[platform_name].id,
                status="done",
                items_found=len(PRODUCTS),
                items_matched=len(PRODUCTS),
                started_at=now,
                finished_at=now,
            )
        )

    db.commit()
    return {
        "skipped": False,
        "users": 7,
        "vendors": 3,
        "products": len(PRODUCTS) + len(PENDING_PRODUCTS),
        "prices": price_count,
        "platforms": 3,
        "categories": len(CATEGORIES),
    }


def main() -> None:
    # Demo accounts (incl. a full admin with a published password) are
    # created ONLY when explicitly opted in (red-team F-01/D-2). The
    # evaluation deployment sets SEED_DEMO_ACCOUNTS=true in render.yaml
    # / docker-compose; everywhere else the seed is a no-op so a fresh
    # deployment never silently gains public demo logins. Tests call
    # seed() directly and are unaffected by this gate.
    if not settings.seed_demo_accounts:
        print(
            "Seed skipped: SEED_DEMO_ACCOUNTS is not enabled "
            "(demo accounts are opt-in)."
        )
        return
    db = SessionLocal()
    try:
        result = seed(db)
        if result.get("skipped"):
            print("Seed skipped: demo data already present.")
        else:
            print(f"Seeded: {result}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
