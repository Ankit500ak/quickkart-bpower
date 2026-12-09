"""Cart vendor attribution: every cart line item must carry the id and
store name of the vendor that sells it, so the cart page can show
"Sold by <vendor>" per item (and the per-vendor checkout split has a
visible basis). Uses a fresh registered customer so the shared demo
cart is untouched.
"""

import uuid


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_cart_items_carry_vendor_id_and_name(client):
    email = f"cart-vendor-{uuid.uuid4().hex[:10]}@demo.in"
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Cart Vendor Tester",
            "email": email,
            "password": "demo1234",
            "role": "customer",
        },
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]

    # Amul Taaza Toned Milk is sold by Fresh Farms Daily ("fresh" vendor);
    # Tata Salt by Daily Needs Store — two items, two vendors.
    for search in ("Amul Taaza Toned Milk", "Tata Salt"):
        resp = client.get("/api/v1/products", params={"search": search})
        product = resp.json()["results"][0]
        resp = client.post(
            "/api/v1/cart/items",
            headers=_auth(token),
            json={"product_id": product["id"], "qty": 1},
        )
        assert resp.status_code == 200, resp.text

    cart = client.get("/api/v1/cart", headers=_auth(token)).json()
    assert len(cart["items"]) == 2
    stores = set()
    for item in cart["items"]:
        assert item["vendor_id"], "each cart item must carry its vendor id"
        assert item["vendor_store"], "each cart item must carry its vendor name"
        stores.add(item["vendor_store"])
    assert stores == {"Fresh Farms Daily", "Daily Needs Store"}
