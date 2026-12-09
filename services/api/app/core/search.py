"""Helpers for user-supplied text search.

`like_pattern` escapes the LIKE wildcards (`%`, `_`) and the escape
character itself in user input, so a search for "%" matches a literal
percent sign instead of every row (red-team finding I-01). Queries
must pass `escape="\\"` to `ilike` so the escaping is honoured on both
Postgres and SQLite.
"""

LIKE_ESCAPE = "\\"


def like_pattern(term: str) -> str:
    escaped = (
        term.replace(LIKE_ESCAPE, LIKE_ESCAPE * 2)
        .replace("%", LIKE_ESCAPE + "%")
        .replace("_", LIKE_ESCAPE + "_")
    )
    return f"%{escaped}%"


# --- Synonyms + fuzzy fallback (real-world gaps build) ----------------------
# Shoppers search the way they speak: Hindi grocery words and common
# spelling variants map to the catalogue's English terms. The map is
# deliberately small and explicit — every entry is a term a customer
# plausibly types for a seeded product.
SYNONYMS: dict[str, list[str]] = {
    "doodh": ["milk"],
    "dudh": ["milk"],
    "dahi": ["curd"],
    "makkhan": ["butter"],
    "anda": ["egg", "eggs"],
    "ande": ["egg", "eggs"],
    "atta": ["atta", "flour"],
    "chawal": ["rice"],
    "cheeni": ["sugar"],
    "chini": ["sugar"],
    "namak": ["salt"],
    "tel": ["oil"],
    "aloo": ["potato"],
    "aalu": ["potato"],
    "pyaaz": ["onion"],
    "pyaz": ["onion"],
    "tamatar": ["tomato"],
    "palak": ["spinach"],
    "kela": ["banana"],
    "seb": ["apple"],
    "chai": ["tea"],
    "noodles": ["noodles", "maggi"],
    "instant noodles": ["maggi", "noodles"],
}


def expand_search_terms(query: str) -> list[str]:
    """The terms to LIKE-match for a query: the query itself plus,
    for every token (or the whole phrase) found in the synonym map,
    its canonical terms. Order-preserving, de-duplicated."""
    terms: list[str] = []
    raw = (query or "").strip()
    if not raw:
        return terms
    terms.append(raw)
    lowered = raw.lower()
    if lowered in SYNONYMS:
        terms.extend(SYNONYMS[lowered])
    for token in lowered.split():
        for mapped in SYNONYMS.get(token, []):
            if mapped not in terms:
                terms.append(mapped)
    return terms


def fuzzy_score(query: str, text: str) -> float:
    """How well `text` (a product name/brand) matches a query that
    exact + synonym search already failed on: the best difflib ratio
    against the whole text or any single token of it.

    Guard against near-anagram false friends ('tomato' must never
    fuzzy-match 'Potato'): a candidate only counts when it shares
    the query's first letter — real typos almost always keep it —
    or is an extremely close match overall (ratio >= 0.85)."""
    import difflib
    import re

    q = (query or "").strip().lower()
    t = (text or "").strip().lower()
    if not q or not t:
        return 0.0
    candidates = [t] + [tok for tok in re.split(r"\W+", t) if tok]
    best = 0.0
    for candidate in candidates:
        ratio = difflib.SequenceMatcher(None, q, candidate).ratio()
        if candidate[:1] == q[:1] or ratio >= 0.85:
            best = max(best, ratio)
    return best


def fuzzy_filter(query: str, items, text_of, cutoff: float = 0.62):
    """The items whose text fuzzily matches the query, best first.
    Used ONLY as a fallback when exact/synonym search found nothing,
    so a typo ('bred', 'malk') still lands somewhere sensible."""
    scored = [
        (fuzzy_score(query, text_of(item)), item) for item in items
    ]
    matches = [(score, item) for score, item in scored if score >= cutoff]
    matches.sort(key=lambda pair: pair[0], reverse=True)
    return [item for _, item in matches]
