"""Regression: the payments-table upgrader must survive production
rows written by the pre-Hyperswitch build (method 'mock_card' /
'mock_upi'). Adding the widened CHECK on top of those rows crashed
the Render deploy at boot; the upgrader now normalises legacy values
first and never raises.
"""

import uuid

import pytest
from sqlalchemy import create_engine, text

from app.db import init_db

_LEGACY_DDL = """
CREATE TABLE payments (
    id CHAR(32) PRIMARY KEY,
    order_id CHAR(32) NOT NULL,
    method VARCHAR(20) NOT NULL
        CHECK (method IN ('mock_card', 'mock_upi', 'cod')),
    amount NUMERIC(12, 2) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'initiated'
        CHECK (status IN ('initiated', 'success', 'failed')),
    provider_ref VARCHAR(120),
    paid_at DATETIME,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
)
"""


def _legacy_engine(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path}/legacy.db")
    with engine.begin() as conn:
        conn.execute(text(_LEGACY_DDL))
        for method in ("mock_card", "mock_upi"):
            conn.execute(
                text(
                    "INSERT INTO payments (id, order_id, method, amount, "
                    "status, created_at, updated_at) VALUES "
                    "(:id, :oid, :m, 100.00, 'success', "
                    "'2026-12-01 00:00:00', '2026-12-01 00:00:00')"
                ),
                {"id": uuid.uuid4().hex, "oid": uuid.uuid4().hex, "m": method},
            )
    return engine


def test_upgrade_normalizes_legacy_methods(tmp_path, monkeypatch):
    legacy = _legacy_engine(tmp_path)
    monkeypatch.setattr(init_db, "engine", legacy)

    init_db.upgrade_payments_table()  # must not raise

    with legacy.connect() as conn:
        methods = [
            r[0] for r in conn.execute(text("SELECT method FROM payments ORDER BY method"))
        ]
        assert methods == ["card", "upi"]  # rows survived, values normalised
        # The widened CHECK is live: new spellings insert, legacy ones fail.
        conn.execute(
            text(
                "INSERT INTO payments (id, order_id, method, amount, "
                "status, created_at, updated_at) VALUES "
                "(:id, :oid, 'card', 50.00, 'initiated', "
                "'2026-12-02 00:00:00', '2026-12-02 00:00:00')"
            ),
            {"id": uuid.uuid4().hex, "oid": uuid.uuid4().hex},
        )
    with legacy.begin() as conn:
        with pytest.raises(Exception):
            conn.execute(
                text(
                    "INSERT INTO payments (id, order_id, method, amount, "
                    "status, created_at, updated_at) VALUES "
                    "(:id, :oid, 'mock_card', 50.00, 'initiated', "
                    "'2026-12-02 00:00:00', '2026-12-02 00:00:00')"
                ),
                {"id": uuid.uuid4().hex, "oid": uuid.uuid4().hex},
            )
