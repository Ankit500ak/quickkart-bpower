"""Product matching: decide whether a raw platform listing is the same
canonical product we already know.

Method (explainable, no ML):
1. Normalise the name: lowercase, strip punctuation, collapse whitespace.
2. Extract the pack size into a structured (quantity_value, quantity_unit),
   standardising units (0.5 L -> 500 ml, 1 kg -> 1000 g). Pack size is a
   hard discriminator: 500 ml never matches 1 L.
3. Compare token sets of what remains (brand + core name + variant words
   like "Toned"/"Full Cream", which ARE discriminators).

Thresholds: similarity >= 0.90 auto-match; 0.75-0.90 is a candidate for
manual review; below that the listing is treated as a new product.
Unmatched listings are never force-matched.
"""

import re
from dataclasses import dataclass

_UNIT_TO_BASE = {
    "ml": ("ml", 1), "l": ("ml", 1000), "litre": ("ml", 1000), "litres": ("ml", 1000),
    "g": ("g", 1), "gm": ("g", 1), "gms": ("g", 1), "kg": ("g", 1000),
    "pc": ("pc", 1), "pcs": ("pc", 1), "piece": ("pc", 1), "pieces": ("pc", 1),
}

_QTY_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(ml|l|litres?|gms?|g|kg|pcs?|pieces?)\b", re.I)
_PUNCT_RE = re.compile(r"[^a-z0-9 ]+")


@dataclass
class Fingerprint:
    tokens: frozenset
    quantity_value: float | None
    quantity_unit: str | None


def normalise_name(name: str) -> str:
    text = _PUNCT_RE.sub(" ", name.lower())
    return " ".join(text.split())


def extract_quantity(text: str) -> tuple[float | None, str | None, str]:
    """Pull the first pack-size mention out of a name; returns
    (value_in_base_unit, base_unit, remaining_text)."""
    match = _QTY_RE.search(text)
    if not match:
        return None, None, text
    value = float(match.group(1))
    unit, factor = _UNIT_TO_BASE[match.group(2).lower()]
    remaining = (text[: match.start()] + text[match.end():]).strip()
    return value * factor, unit, remaining


def fingerprint(name: str) -> Fingerprint:
    normalised = normalise_name(name)
    value, unit, remaining = extract_quantity(normalised)
    return Fingerprint(
        tokens=frozenset(remaining.split()),
        quantity_value=value,
        quantity_unit=unit,
    )


def token_similarity(a: frozenset, b: frozenset) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def match_score(listing_name: str, product_name: str) -> float:
    """0.0 when pack sizes differ (hard rule), else token similarity."""
    lf, pf = fingerprint(listing_name), fingerprint(product_name)
    if (lf.quantity_value, lf.quantity_unit) != (pf.quantity_value, pf.quantity_unit):
        return 0.0
    return token_similarity(lf.tokens, pf.tokens)


AUTO_MATCH = 0.90
REVIEW_MATCH = 0.75


def classify(score: float) -> str:
    if score >= AUTO_MATCH:
        return "auto"
    if score >= REVIEW_MATCH:
        return "review"
    return "new"
