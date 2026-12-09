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
