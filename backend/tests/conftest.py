import os

os.environ["DATABASE_URL"] = "sqlite:///./test_crm.db"

from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.database import DB_PATH, connect, init_db
from app.main import app

DATA = Path(__file__).resolve().parents[2] / "data"


@pytest.fixture(autouse=True)
def fresh_db():
    """Every test starts from a new, empty database file."""
    Path(DB_PATH).unlink(missing_ok=True)
    with closing(connect()) as db:
        init_db(db)
    yield
    Path(DB_PATH).unlink(missing_ok=True)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def auth_client(client: TestClient) -> TestClient:
    r = client.post("/api/auth/signup", json={"email": "t@example.com", "full_name": "T", "password": "password123"})
    client.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    return client


@pytest.fixture
def load_csv():
    """Load a sample CSV for payments / activities / accounts straight into the DB (these have no upload API)."""
    from app.claims.related_import import import_accounts_csv, import_activities_csv, import_payments_csv
    loaders = {"payments": import_payments_csv, "activities": import_activities_csv, "accounts": import_accounts_csv}

    def load(kind: str, text: str | None = None) -> dict:
        if text is None:
            text = (DATA / f"{kind}.csv").read_text()
        with closing(connect()) as db:
            result = loaders[kind](db, text)
            db.commit()
        return result.model_dump()

    return load
