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
"""

from sqlalchemy import inspect, text

from .. import models  # noqa: F401  (registers all models)
from ..models.orders import Payment
from .base import Base, engine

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


def _add_missing_payment_columns(conn) -> None:
    existing = {c["name"] for c in inspect(conn).get_columns("payments")}
    for name, ddl in _PAYMENT_COLUMNS.items():
        if name not in existing:
            conn.execute(text(f"ALTER TABLE payments ADD COLUMN {name} {ddl}"))


def _upgrade_postgres_checks(conn) -> None:
    # Named CHECKs from the old model would reject the new method and
    # status values; replace them with the widened sets (idempotent).
    for name, check in (
        ("ck_payments_method", _METHOD_CHECK),
        ("ck_payments_status", _STATUS_CHECK),
    ):
        conn.execute(text(f"ALTER TABLE payments DROP CONSTRAINT IF EXISTS {name}"))
        conn.execute(text(f"ALTER TABLE payments ADD CONSTRAINT {name} CHECK ({check})"))


def _upgrade_sqlite_checks(conn) -> None:
    row = conn.execute(
        text("SELECT sql FROM sqlite_master WHERE type='table' AND name='payments'")
    ).scalar()
    if not row or "mock_card" not in row:
        return  # fresh table (already new DDL) or nothing to do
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
        conn.execute(
            text(f"INSERT INTO payments ({cols}) SELECT {cols} FROM payments_pre_hyperswitch")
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
        if dialect == "postgresql":
            _upgrade_postgres_checks(conn)
        elif dialect == "sqlite":
            _upgrade_sqlite_checks(conn)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    upgrade_payments_table()
    tables = sorted(Base.metadata.tables.keys())
    print(f"Created {len(tables)} tables: {', '.join(tables)}")


if __name__ == "__main__":
    init_db()
