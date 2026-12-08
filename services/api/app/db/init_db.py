"""Create the full schema on the configured database.

Usage:
    python -m app.db.init_db

Works on a fresh Postgres (docker compose) or the SQLite fallback —
SQLAlchemy create_all from the same models, so dev and prod schemas
cannot drift. (Alembic is wired up later for incremental migrations;
create_all is the Day-1 bootstrap.)
"""

from .. import models  # noqa: F401  (registers all models)
from .base import Base, engine


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    tables = sorted(Base.metadata.tables.keys())
    print(f"Created {len(tables)} tables: {', '.join(tables)}")


if __name__ == "__main__":
    init_db()
