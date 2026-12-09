"""Create the full schema on the configured database.

Usage:
    python -m app.db.init_db

Works on a fresh Postgres (docker compose) or the SQLite fallback —
SQLAlchemy create_all from the same models, so dev and prod schemas
cannot drift. (Alembic is wired up later for incremental migrations;
create_all is the Day-1 bootstrap.)

One wrinkle: create_all never ALTERs an existing table, so the
payments table's Hyperswitch upgrade (new provider columns, widened
method/status CHECKs — see app/models/orders.py) is applied by the
small additive upgrader below. It only ever ADDS nullable columns and
widens constraints; existing rows are preserved on both Postgres and
SQLite (SQLite gets a copy-preserving table rebuild, its only way to
change a CHECK constraint).

Legacy payment-method values in existing rows are normalised
(``mock_card`` → ``card``, ``mock_upi`` → ``upi``, null/empty →
``cod``) — the pre-Hyperswitch build wrote ``mock_*`` rows into
production, and adding the new CHECK on top of them made the deploy
crash at boot. The legacy CHECK itself rejects the new spellings, so
Postgres drops it before the UPDATEs and SQLite normalises inside
its rebuild copy. The upgrader must never take the app down:
unexpected values are left in place with a warning and the affected
constraint upgrade is skipped, not raised.
"""

import logging

from sqlalchemy import inspect, text

from .. import models  # noqa: F401  (registers all models)
from ..models.orders import Payment
from .base import Base, engine

logger = logging.getLogger(__name__)

# Additive payments columns (name → DDL type). All nullable.
_PAYMENT_COLUMNS = {
    "provider": "VARCHAR(30)",
    "provider_payment_id": "VARCHAR(120)",
    "provider_status": "VARCHAR(40)",
    "status_history": "JSON",
    "instrument_label": "VARCHAR(60)",
    "error_message": "VARCHAR(255)",
}
_METHOD_CHECK = "method IN ('card', 'upi', 'cod', 'test')"
_STATUS_CHECK = "status IN ('initiated', 'processing', 'success', 'failed')"
_ALLOWED_METHODS = ("card", "upi", "cod", "test")
# Pre-Hyperswitch method spellings still present in production rows.
_LEGACY_METHOD_MAP = {"mock_card": "card", "mock_upi": "upi"}


def _add_missing_payment_columns(conn) -> None:
    existing = {c["name"] for c in inspect(conn).get_columns("payments")}
    for name, ddl in _PAYMENT_COLUMNS.items():
        if name not in existing:
            conn.execute(text(f"ALTER TABLE payments ADD COLUMN {name} {ddl}"))


def _normalize_legacy_payment_methods(conn) -> None:
    """Rewrite pre-Hyperswitch method values in existing rows so the
    widened CHECK can be added on top of them. Unknown values are NOT
    guessed at: they are left untouched and reported, and the caller
    then skips the constraint step instead of crashing the boot."""
    for legacy, current in _LEGACY_METHOD_MAP.items():
        conn.execute(
            text("UPDATE payments SET method = :current WHERE method = :legacy"),
            {"current": current, "legacy": legacy},
        )
    conn.execute(
        text("UPDATE payments SET method = 'cod' WHERE method IS NULL OR method = ''")
    )
    allowed = ", ".join(f"'{m}'" for m in _ALLOWED_METHODS)
    unexpected = [
        r[0]
        for r in conn.execute(
            text(
                f"SELECT DISTINCT method FROM payments "
                f"WHERE method NOT IN ({allowed})"
            )
        )
    ]
    if unexpected:
        logger.warning(
            "payments upgrade: leaving unexpected legacy method values "
            "untouched: %s",
            unexpected,
        )


def _unexpected_values(conn, column: str, check: str) -> int:
    return conn.execute(
        text(f"SELECT COUNT(*) FROM payments WHERE {column} IS NULL OR NOT ({check})")
    ).scalar()


def _upgrade_postgres_checks() -> None:
    # Phase 1: drop the legacy CHECKs, THEN normalise the legacy rows.
    # The order matters — the old CHECK (method IN ('mock_card', …))
    # itself rejects the new spellings, so an in-place UPDATE to
    # 'card'/'upi' is impossible until the old constraint is gone.
    try:
        with engine.begin() as conn:
            for name in ("ck_payments_method", "ck_payments_status"):
                conn.execute(
                    text(f"ALTER TABLE payments DROP CONSTRAINT IF EXISTS {name}")
                )
            _normalize_legacy_payment_methods(conn)
    except Exception:
        logger.exception(
            "payments upgrade: legacy drop/normalise failed; continuing "
            "boot without the constraint upgrade"
        )
        return
    # Phase 2: add the widened CHECKs. Each gets its own transaction
    # and its own guard: if rows still violate the new set (unexpected
    # legacy values), or the DDL fails for any reason, log and skip —
    # a constraint upgrade must never take the app down at boot again.
    for name, column, check in (
        ("ck_payments_method", "method", _METHOD_CHECK),
        ("ck_payments_status", "status", _STATUS_CHECK),
    ):
        try:
            with engine.begin() as conn:
                if _unexpected_values(conn, column, check):
                    logger.warning(
                        "payments upgrade: skipping %s — existing rows "
                        "still violate the new value set",
                        name,
                    )
                    continue
                conn.execute(
                    text(f"ALTER TABLE payments ADD CONSTRAINT {name} CHECK ({check})")
                )
        except Exception:
            logger.exception(
                "payments upgrade: failed to add %s; continuing boot "
                "without it",
                name,
            )


def _upgrade_sqlite_checks(conn) -> None:
    row = conn.execute(
        text("SELECT sql FROM sqlite_master WHERE type='table' AND name='payments'")
    ).scalar()
    if not row or "mock_card" not in row:
        return  # fresh table (already new DDL) or nothing to do
    # Legacy spellings cannot be UPDATEd in place on SQLite either —
    # the old CHECK rejects the new values — so they are normalised by
    # the CASE in the rebuild copy below. Values that are neither
    # current, known-legacy, nor empty are NOT guessed at: skip the
    # rebuild with a warning rather than crash the boot.
    known = set(_ALLOWED_METHODS) | set(_LEGACY_METHOD_MAP) | {None, ""}
    present = {
        r[0] for r in conn.execute(text("SELECT DISTINCT method FROM payments"))
    }
    if present - known:
        logger.warning(
            "payments upgrade: skipping SQLite table rebuild — "
            "unexpected legacy method values remain: %s",
            sorted(present - known, key=str),
        )
        return
    # SQLite cannot alter a CHECK in place — rebuild, preserving rows.
    conn.execute(text("PRAGMA foreign_keys=OFF"))
    try:
        conn.execute(text("ALTER TABLE payments RENAME TO payments_pre_hyperswitch"))
        Payment.__table__.create(conn)
        old_cols = {
            r[1] for r in conn.execute(text("PRAGMA table_info(payments_pre_hyperswitch)"))
        }
        common = [c.name for c in Payment.__table__.columns if c.name in old_cols]
        cols = ", ".join(common)
        method_case = (
            "CASE WHEN method IS NULL OR method = '' THEN 'cod' "
            "WHEN method = 'mock_card' THEN 'card' "
            "WHEN method = 'mock_upi' THEN 'upi' ELSE method END"
        )
        select_cols = ", ".join(
            method_case if c == "method" else c for c in common
        )
        conn.execute(
            text(
                f"INSERT INTO payments ({cols}) SELECT {select_cols} "
                "FROM payments_pre_hyperswitch"
            )
        )
        conn.execute(text("DROP TABLE payments_pre_hyperswitch"))
    finally:
        conn.execute(text("PRAGMA foreign_keys=ON"))


def upgrade_payments_table() -> None:
    """Idempotently bring an existing payments table up to the
    Hyperswitch-era schema. No-op on a fresh database."""
    with engine.begin() as conn:
        if "payments" not in inspect(conn).get_table_names():
            return
        _add_missing_payment_columns(conn)
        dialect = conn.dialect.name
        if dialect == "sqlite":
            # Normalisation happens inside the rebuild copy (the old
            # CHECK forbids updating the values in place).
            _upgrade_sqlite_checks(conn)
    if dialect == "postgresql":
        # Drops the legacy CHECKs, normalises rows, then adds the
        # widened CHECKs — each step guarded, never raises.
        _upgrade_postgres_checks()


# --- Real-world-gaps additive columns --------------------------------------
# The gaps build (delivery fee, refunds, vendor store address, audit,
# deliveries) adds columns to tables that already exist in deployed
# databases. create_all never ALTERs, so each new column is applied
# here, additively and idempotently. NOT NULL columns carry a DEFAULT
# so existing rows are backfilled by the ALTER itself.
_ADDITIVE_COLUMNS: dict[str, dict[str, str]] = {
    "orders": {
        "delivery_fee": "NUMERIC(12, 2) NOT NULL DEFAULT 0",
        "refunded_amount": "NUMERIC(12, 2) NOT NULL DEFAULT 0",
    },
    "vendors": {
        "address_line": "TEXT",
        "city": "VARCHAR(80)",
        "pincode": "VARCHAR(10)",
        "gstin": "VARCHAR(15)",
        "fssai_licence": "VARCHAR(14)",
    },
    "commissions": {
        "reversed_at": "TIMESTAMP",
    },
}


def upgrade_additive_columns() -> None:
    """Add any missing gaps-build columns to existing tables.
    No-op on a fresh database (create_all already made them)."""
    with engine.begin() as conn:
        tables = set(inspect(conn).get_table_names())
        for table, columns in _ADDITIVE_COLUMNS.items():
            if table not in tables:
                continue
            existing = {c["name"] for c in inspect(conn).get_columns(table)}
            for name, ddl in columns.items():
                if name not in existing:
                    conn.execute(
                        text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")
                    )


# --- Users role widening (delivery partners) --------------------------------
# The gaps build adds role='delivery' to ck_users_role. Existing
# databases carry the 3-role CHECK; the wider set is a superset of the
# old one, so no row can violate it — the upgrade is a pure constraint
# swap. Guarded like the payments upgrade: a failure logs and the
# boot continues (partners simply cannot be created until it lands).

_ROLE_CHECK = "role IN ('customer', 'vendor', 'admin', 'delivery')"


def _upgrade_users_role_postgres() -> None:
    try:
        with engine.begin() as conn:
            conn.execute(
                text("ALTER TABLE users DROP CONSTRAINT IF EXISTS ck_users_role")
            )
            conn.execute(
                text(
                    f"ALTER TABLE users ADD CONSTRAINT ck_users_role "
                    f"CHECK ({_ROLE_CHECK})"
                )
            )
    except Exception:
        logger.exception(
            "users role upgrade failed; continuing boot without it"
        )


def _upgrade_users_role_sqlite(conn) -> None:
    row = conn.execute(
        text("SELECT sql FROM sqlite_master WHERE type='table' AND name='users'")
    ).scalar()
    if not row or "'delivery'" in row:
        return  # fresh table (already widened) or nothing to do
    from ..models.users import User

    # SQLite cannot alter a CHECK in place — rebuild, preserving
    # rows. legacy_alter_table keeps other tables' foreign keys
    # pointing at the name "users" (the new table) instead of
    # rewriting them to the renamed old table.
    conn.execute(text("PRAGMA foreign_keys=OFF"))
    conn.execute(text("PRAGMA legacy_alter_table=ON"))
    try:
        # SQLite index names are global: the renamed table would keep
        # ix_users_email and the fresh table's CREATE INDEX would
        # collide with it. Drop the explicit indexes first — the new
        # table recreates them.
        index_names = [
            r[0]
            for r in conn.execute(
                text(
                    "SELECT name FROM sqlite_master WHERE type='index' "
                    "AND tbl_name='users' AND sql IS NOT NULL"
                )
            )
        ]
        for name in index_names:
            conn.execute(text(f'DROP INDEX IF EXISTS "{name}"'))
        conn.execute(text("ALTER TABLE users RENAME TO users_pre_delivery_role"))
        User.__table__.create(conn)
        old_cols = {
            r[1]
            for r in conn.execute(text("PRAGMA table_info(users_pre_delivery_role)"))
        }
        common = [c.name for c in User.__table__.columns if c.name in old_cols]
        cols = ", ".join(common)
        conn.execute(
            text(f"INSERT INTO users ({cols}) SELECT {cols} FROM users_pre_delivery_role")
        )
        conn.execute(text("DROP TABLE users_pre_delivery_role"))
    finally:
        conn.execute(text("PRAGMA legacy_alter_table=OFF"))
        conn.execute(text("PRAGMA foreign_keys=ON"))


def upgrade_users_role() -> None:
    """Widen ck_users_role to include 'delivery' on existing DBs."""
    with engine.begin() as conn:
        if "users" not in inspect(conn).get_table_names():
            return
        if conn.dialect.name == "sqlite":
            _upgrade_users_role_sqlite(conn)
    if engine.dialect.name == "postgresql":
        _upgrade_users_role_postgres()


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    upgrade_payments_table()
    upgrade_additive_columns()
    upgrade_users_role()
    tables = sorted(Base.metadata.tables.keys())
    print(f"Created {len(tables)} tables: {', '.join(tables)}")


if __name__ == "__main__":
    init_db()
