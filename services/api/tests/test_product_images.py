"""Product images (audit Task 1 GAP): every seeded product carries a
locally shipped pack illustration, and every compare price row
resolves to a renderable image (its own listing image, else the
product's). The referenced files must actually exist in the web app's
public/ folder — a URL that 404s is the letter-tile bug in disguise.
"""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
PUBLIC = REPO_ROOT / "apps" / "web" / "public"


def test_every_compared_product_and_price_row_has_an_image(client):
    resp = client.get("/api/v1/compare/search", params={"q": ""})
    assert resp.status_code == 200
    results = resp.json()["results"]
    assert len(results) >= 15  # the seeded catalog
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


def test_marketplace_products_have_images(client):
    resp = client.get("/api/v1/products", params={"page_size": 100})
    assert resp.status_code == 200
    results = resp.json()["results"]
    assert len(results) >= 15
    for product in results:
        assert product["image_url"], product["name"]
        assert (PUBLIC / product["image_url"].lstrip("/")).exists()
