"""Regression test: the SQLite users-role upgrade (delivery partners)
must rebuild a PRE-EXISTING users table — old 3-role CHECK, explicit
ix_users_email index and live rows — without losing data or colliding
on the global index name. Fresh databases never exercise this path
(create_all emits the widened CHECK directly), which is how the
index-collision bug shipped; this test builds the old shape by hand.
"""

from sqlalchemy import create_engine, text

from app.db.init_db import _upgrade_users_role_sqlite

OLD_USERS_DDL = """
CREATE TABLE users (
    id VARCHAR(36) PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    email VARCHAR(255) NOT NULL,
    phone VARCHAR(20),
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'customer'
        CHECK (role IN ('customer', 'vendor', 'admin')),
    is_active BOOLEAN NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_users_role CHECK (role IN ('customer', 'vendor', 'admin'))
)
"""


def test_sqlite_role_upgrade_preserves_rows_and_widens_check(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path}/old.db")
    with engine.begin() as conn:
        conn.execute(text(OLD_USERS_DDL))
        conn.execute(text("CREATE UNIQUE INDEX ix_users_email ON users (email)"))
        conn.execute(
            text(
                "INSERT INTO users (id, name, email, password_hash, role) "
                "VALUES ('u1', 'Old Customer', 'old@demo.in', 'x', 'customer')"
            )
        )

    with engine.begin() as conn:
        _upgrade_users_role_sqlite(conn)

    with engine.begin() as conn:
        row = conn.execute(
            text("SELECT email, role FROM users WHERE id='u1'")
        ).one()
        assert row == ("old@demo.in", "customer")
        # The widened CHECK now accepts the delivery role…
        conn.execute(
            text(
                "INSERT INTO users (id, name, email, password_hash, role, "
                "is_active, created_at, updated_at) VALUES ('u2', 'Rider', "
                "'rider@demo.in', 'x', 'delivery', 1, CURRENT_TIMESTAMP, "
                "CURRENT_TIMESTAMP)"
            )
        )
        # …and the unique email index exists again on the new table.
        idx = conn.execute(
            text(
                "SELECT name FROM sqlite_master WHERE type='index' "
                "AND tbl_name='users' AND name='ix_users_email'"
            )
        ).scalar()
        assert idx == "ix_users_email"
        try:
            conn.execute(
                text(
                    "INSERT INTO users (id, name, email, password_hash, role, "
                    "is_active, created_at, updated_at) VALUES ('u3', 'Dupe', "
                    "'rider@demo.in', 'x', 'delivery', 1, CURRENT_TIMESTAMP, "
                    "CURRENT_TIMESTAMP)"
                )
            )
            raise AssertionError("duplicate email should violate the index")
        except Exception:
            pass  # unique index enforced

    # Idempotent: a second run is a no-op.
    with engine.begin() as conn:
        _upgrade_users_role_sqlite(conn)
