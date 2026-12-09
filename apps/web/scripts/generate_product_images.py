"""Generate the demo catalog's product illustrations.

Why local illustrations: the demo's price rows are snapshots (see
docs/DATA_SOURCES.md) — no platform CDN image was ever captured from
this build environment, and hotlinking platform CDNs is unreliable
(they refuse hotlinks / geo-fence). So every seeded product ships with
a locally drawn pack illustration in public/products/, and every
category has a fallback in public/categories/ that ProductTile drops
to if a product image ever fails to load. When a collector runs live
it overwrites the price row's image_url with the platform's own image
— the illustrations are the snapshot-tier visual, labelled as such.

These are illustrations, not photographs, and are not presented as
the platforms' product photography anywhere in the UI or docs.

Usage: python3 apps/web/scripts/generate_product_images.py
"""

import html
from pathlib import Path

PUBLIC = Path(__file__).resolve().parents[1] / "public"

# slug, label line 1 (brand), label line 2 (product), pack size,
# shape, body colour, band colour, category slug
PRODUCTS = [
    ("amul-taaza-toned-milk", "Amul", "Taaza Toned Milk", "500 ml", "carton", "#fdfdf8", "#1d4ed8", "dairy-bread-eggs"),
    ("amul-curd", "Amul", "Curd", "400 g", "tub", "#fdfdf8", "#1d4ed8", "dairy-bread-eggs"),
    ("amul-butter", "Amul", "Butter", "100 g", "box", "#fef9c3", "#1d4ed8", "dairy-bread-eggs"),
    ("farm-eggs", "Farm Fresh", "Eggs", "12 pcs", "tray", "#fef3c7", "#b45309", "dairy-bread-eggs"),
    ("tata-salt", "Tata", "Salt", "1 kg", "pouch", "#eff6ff", "#1e40af", "masala-oil-more"),
    ("aashirvaad-atta", "Aashirvaad", "Shudh Chakki Atta", "5 kg", "sack", "#fff7ed", "#ea580c", "atta-rice-dal"),
    ("india-gate-basmati-rice", "India Gate", "Basmati Rice", "1 kg", "sack", "#fdf2f8", "#9f1239", "atta-rice-dal"),
    ("tata-sampann-toor-dal", "Tata Sampann", "Toor Dal", "1 kg", "pouch", "#fefce8", "#a16207", "atta-rice-dal"),
    ("madhur-sugar", "Madhur", "Sugar", "1 kg", "pouch", "#fdf4ff", "#a21caf", "masala-oil-more"),
    ("fortune-sunflower-oil", "Fortune", "Sun Lite Sunflower Oil", "1 L", "bottle", "#fefce8", "#ca8a04", "masala-oil-more"),
    ("onion", "Local", "Onion", "1 kg", "produce", "#fdf2f8", "#be185d", "fruits-vegetables"),
    ("potato", "Local", "Potato", "1 kg", "produce", "#fef3c7", "#92400e", "fruits-vegetables"),
    ("robusta-banana", "Local", "Robusta Banana", "6 pcs", "produce", "#fefce8", "#eab308", "fruits-vegetables"),
    ("tomato", "Local", "Tomato", "500 g", "produce", "#fef2f2", "#dc2626", "fruits-vegetables"),
    ("spinach", "Local", "Spinach", "250 g", "produce", "#f0fdf4", "#16a34a", "fruits-vegetables"),
    ("maggi-masala-noodles", "Maggi", "Masala Noodles", "70 g", "pouch", "#fef2f2", "#dc2626", "snacks-instant-food"),
    ("nescafe-classic-coffee", "Nescafe", "Classic Instant Coffee", "45 g", "jar", "#fafaf9", "#7c2d12", "masala-oil-more"),
]

# category slug, display name, shape, body, band
CATEGORIES = [
    ("dairy-bread-eggs", "Dairy, Bread & Eggs", "carton", "#f0fdf4", "#15803d"),
    ("fruits-vegetables", "Fruits & Vegetables", "produce", "#f0fdf4", "#16a34a"),
    ("atta-rice-dal", "Atta, Rice & Dal", "sack", "#fff7ed", "#ea580c"),
    ("masala-oil-more", "Masala, Oil & More", "bottle", "#fefce8", "#ca8a04"),
    ("snacks-instant-food", "Snacks & Instant Food", "pouch", "#fef2f2", "#dc2626"),
]


def _shape(shape: str, body: str, band: str) -> str:
    """The pack silhouette, centred on a 400x300 canvas."""
    if shape == "carton":
        return f"""
  <path d="M140 92 L200 58 L260 92 L260 96 L140 96 Z" fill="{band}"/>
  <rect x="140" y="96" width="120" height="150" rx="8" fill="{body}" stroke="#00000018"/>
  <rect x="140" y="120" width="120" height="34" fill="{band}"/>"""
    if shape == "bottle":
        return f"""
  <rect x="182" y="52" width="36" height="26" rx="5" fill="{band}"/>
  <path d="M178 78 L222 78 L236 116 L236 238 Q236 250 224 250 L176 250 Q164 250 164 238 L164 116 Z" fill="{body}" stroke="#00000018"/>
  <rect x="164" y="128" width="72" height="52" fill="{band}"/>"""
    if shape == "jar":
        return f"""
  <rect x="150" y="66" width="100" height="20" rx="8" fill="{band}"/>
  <path d="M154 86 L246 86 L240 240 Q239 250 229 250 L171 250 Q161 250 160 240 Z" fill="{body}" stroke="#00000018"/>
  <rect x="160" y="126" width="80" height="52" fill="{band}"/>"""
    if shape == "tub":
        return f"""
  <rect x="138" y="86" width="124" height="18" rx="9" fill="{band}"/>
  <path d="M144 104 L256 104 L248 238 Q247 248 237 248 L163 248 Q153 248 152 238 Z" fill="{body}" stroke="#00000018"/>
  <rect x="152" y="132" width="96" height="44" fill="{band}"/>"""
    if shape == "tray":
        return f"""
  <g fill="{body}" stroke="#00000022">
    <ellipse cx="162" cy="150" rx="26" ry="32"/><ellipse cx="200" cy="142" rx="26" ry="32"/>
    <ellipse cx="238" cy="150" rx="26" ry="32"/><ellipse cx="162" cy="196" rx="26" ry="32"/>
    <ellipse cx="200" cy="188" rx="26" ry="32"/><ellipse cx="238" cy="196" rx="26" ry="32"/>
  </g>
  <rect x="126" y="222" width="148" height="16" rx="8" fill="{band}"/>"""
    if shape == "sack":
        return f"""
  <path d="M148 84 Q200 66 252 84 L258 238 Q258 250 246 250 L154 250 Q142 250 142 238 Z" fill="{body}" stroke="#00000018"/>
  <path d="M148 84 Q200 100 252 84 L254 112 Q200 128 146 112 Z" fill="{band}"/>"""
    if shape == "box":
        return f"""
  <rect x="128" y="96" width="144" height="140" rx="10" fill="{body}" stroke="#00000018"/>
  <rect x="128" y="96" width="144" height="40" rx="10" fill="{band}"/>"""
    if shape == "produce":
        return f"""
  <g fill="{body}" stroke="#00000022">
    <circle cx="168" cy="168" r="42"/><circle cx="226" cy="158" r="48"/><circle cx="196" cy="204" r="40"/>
  </g>
  <path d="M226 112 Q236 92 256 90 Q250 112 230 118 Z" fill="{band}"/>"""
    # pouch (default)
    return f"""
  <path d="M146 78 L254 78 L262 240 Q262 250 252 250 L148 250 Q138 250 138 240 Z" fill="{body}" stroke="#00000018"/>
  <rect x="142" y="104" width="116" height="40" fill="{band}"/>"""


def render(slug: str, brand: str, name: str, qty: str, shape: str, body: str, band: str) -> str:
    """Pack illustration (shape scaled into the top ~75% of the canvas)
    with a uniform caption block below: brand, then name · pack size.
    Captions live outside the silhouette so narrow shapes (bottle, jar)
    never clip text."""
    brand_e = html.escape(brand)
    name_e = html.escape(name)
    caption = name_e if qty == "category" else f"{name_e} · {html.escape(qty)}"
    # Category tiles are shown small (home rail): crop the viewBox to
    # the artwork itself — the full poster (with its baked-in caption)
    # shrinks to an unreadable thumbnail there. Product posters keep
    # the full frame; their captions are part of the packshot look.
    view_box = "115 55 170 150" if qty == "category" else "0 0 400 300"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view_box}" role="img" aria-label="{brand_e} {name_e}">
  <rect width="400" height="300" fill="#f6f7f4"/>
  <ellipse cx="200" cy="226" rx="92" ry="10" fill="#00000014"/>
  <g transform="translate(200 128) scale(0.8) translate(-200 -150)">
  {_shape(shape, body, band)}
  </g>
  <text x="200" y="258" text-anchor="middle" font-family="Arial, Helvetica, sans-serif" font-size="20" font-weight="bold" fill="#262626">{brand_e}</text>
  <text x="200" y="280" text-anchor="middle" font-family="Arial, Helvetica, sans-serif" font-size="14" fill="#525252">{caption}</text>
</svg>
"""


def main() -> None:
    products_dir = PUBLIC / "products"
    categories_dir = PUBLIC / "categories"
    products_dir.mkdir(parents=True, exist_ok=True)
    categories_dir.mkdir(parents=True, exist_ok=True)
    for slug, brand, name, qty, shape, body, band, _cat in PRODUCTS:
        (products_dir / f"{slug}.svg").write_text(
            render(slug, brand, name, qty, shape, body, band)
        )
    for slug, name, shape, body, band in CATEGORIES:
        (categories_dir / f"{slug}.svg").write_text(
            render(slug, "QuickKart", name, "category", shape, body, band)
        )
    print(f"Wrote {len(PRODUCTS)} product + {len(CATEGORIES)} category illustrations")


if __name__ == "__main__":
    main()
