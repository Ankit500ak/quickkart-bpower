import os
import tempfile

# Point the app at a throwaway SQLite DB *before* importing app modules
# (the engine is built from settings at import time).
_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp.name}"
os.environ["JWT_SECRET"] = "test-secret-test-secret-test-secret"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db.base import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.seed.seed_data import seed  # noqa: E402
from app.db.base import SessionLocal  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def seeded_db():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed(db)
    finally:
        db.close()
    yield


@pytest.fixture(scope="session")
def client():
    return TestClient(app)


@pytest.fixture(scope="session")
def customer_token(client):
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "customer@demo.in", "password": "demo1234"},
    )
    assert resp.status_code == 200
    return resp.json()["access_token"]
