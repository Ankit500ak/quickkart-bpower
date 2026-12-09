"""Product images (audit Task 1 GAP): every SEEDED product carries a
locally shipped real product photograph (retailer-CDN packshot,
provenance in docs/DATA_SOURCES.md), and every compare price row
resolves to a renderable image (its own listing image, else the
product's). The referenced files must actually exist in the web app's
public/ folder — a URL that 404s is the letter-tile bug in disguise.

Scoped to the seeded catalog by name: other test modules create
vendor products without images, and those are not this test's subject
(their tiles fall back to the category illustration, asserted here to
exist for every seeded category).
"""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
PUBLIC = REPO_ROOT / "apps" / "web" / "public"

SEEDED_PRODUCTS = {
    "Amul Taaza Toned Milk",
    "Tata Salt",
    "Aashirvaad Shudh Chakki Atta",
    "Fortune Sun Lite Sunflower Oil",
    "Maggi Masala Noodles",
    "Amul Curd",
    "Amul Butter",
    "Farm Eggs",
    "India Gate Basmati Rice",
    "Tata Sampann Toor Dal",
    "Madhur Sugar",
    "Onion",
    "Potato",
    "Robusta Banana",
    "Nescafe Classic Instant Coffee",
}


def test_every_seeded_product_and_price_row_has_an_image(client):
    resp = client.get("/api/v1/compare/search", params={"q": ""})
    assert resp.status_code == 200
    results = [r for r in resp.json()["results"] if r["name"] in SEEDED_PRODUCTS]
    assert len(results) == len(SEEDED_PRODUCTS)
    for product in results:
        assert product["image_url"], product["name"]
        assert product["image_url"].startswith("/products/")
        assert (PUBLIC / product["image_url"].lstrip("/")).exists(), (
            product["image_url"]
        )
        assert product["category_slug"]
        # The tile's category fallback must exist too.
        fallback = PUBLIC / "categories" / f"{product['category_slug']}.svg"
        assert fallback.exists(), fallback
        for row in product["prices"]:
            assert row["image_url"], (product["name"], row["platform"])


def test_marketplace_seeded_products_have_images(client):
    resp = client.get("/api/v1/products", params={"page_size": 100})
    assert resp.status_code == 200
    results = [r for r in resp.json()["results"] if r["name"] in SEEDED_PRODUCTS]
    assert len(results) == len(SEEDED_PRODUCTS)
    for product in results:
        assert product["image_url"], product["name"]
        assert (PUBLIC / product["image_url"].lstrip("/")).exists()
