"""Dump the PostgreSQL DDL for all models into db/schema.sql.

Review artifact only — the runtime schema is created by app.db.init_db
(create_all) or Alembic, from the same models, so this file cannot drift
from the code unless someone forgets to re-run this script.

Usage (from services/api/):
    python scripts/dump_schema.py
"""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from sqlalchemy.dialects import postgresql  # noqa: E402
from sqlalchemy.schema import CreateTable  # noqa: E402

from app import models  # noqa: E402,F401
from app.db.base import Base  # noqa: E402


def main() -> None:
    out = pathlib.Path(__file__).resolve().parents[3] / "db" / "schema.sql"
    chunks = [
        "-- QuickKart Compare — PostgreSQL DDL generated from SQLAlchemy models.",
        "-- Source of truth: services/api/app/models/. Regenerate: python scripts/dump_schema.py",
        "",
    ]
    for table in Base.metadata.sorted_tables:
        ddl = str(
            CreateTable(table).compile(dialect=postgresql.dialect())
        ).strip()
        chunks.append(ddl + ";\n")
    out.write_text("\n".join(chunks))
    print(f"Wrote {out} ({len(Base.metadata.tables)} tables)")


if __name__ == "__main__":
    main()
