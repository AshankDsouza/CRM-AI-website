"""Initialise the database: demo users, then sample data from the CSV files in data/.

Safe to run repeatedly:
  - existing users are left alone;
  - each table is loaded from its CSV only while that table is still empty, so restarting never
    overwrites changes made in the app (e.g. a claim's status).

Usage (from backend/):  .venv/bin/python -m app.seed
The CSV folder defaults to <repo>/data; set SEED_DATA_DIR to use another one (Docker mounts it at /seed-data).
"""
import os
import sqlite3
from collections.abc import Callable
from contextlib import closing
from pathlib import Path

from .claims.normalize import CsvFormatError, parse_claims_csv
from .claims.related_import import import_accounts_csv, import_activities_csv, import_payments_csv
from .claims.schemas import ImportResult
from .claims.service import import_rows
from .database import connect, init_db, utcnow
from .security import hash_password

DEMO_USERS = [
    {"email": "alice.white@crm.com", "full_name": "Alice White", "password": "test@123"},
]

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def _import_claims(db: sqlite3.Connection, text: str) -> ImportResult:
    return import_rows(db, parse_claims_csv(text))


# Order matters: payments and activities attach to existing claims.
# (file, table it fills, loader)
SEED_FILES: list[tuple[str, str, Callable[[sqlite3.Connection, str], ImportResult]]] = [
    ("accounts.csv", "accounts", import_accounts_csv),
    ("claims.csv", "claims", _import_claims),
    ("payments.csv", "payments", import_payments_csv),
    ("activities.csv", "activities", import_activities_csv),
]


def seed_users(db: sqlite3.Connection) -> None:
    for u in DEMO_USERS:
        if db.execute("SELECT 1 FROM users WHERE email = ?", (u["email"],)).fetchone():
            print(f"exists:  {u['email']}")
            continue
        db.execute(
            "INSERT INTO users (email, full_name, hashed_password, created_at) VALUES (?, ?, ?, ?)",
            (u["email"], u["full_name"], hash_password(u["password"]), utcnow()),
        )
        print(f"created: {u['email']}")
    db.commit()


def seed_data(db: sqlite3.Connection, data_dir: Path) -> None:
    if not data_dir.is_dir():
        print(f"no data folder at {data_dir}: skipping sample data")
        return
    for filename, table, load in SEED_FILES:
        path = data_dir / filename
        if not path.is_file():
            print(f"skipped: {table} ({filename} not found)")
            continue
        # table comes from SEED_FILES above, never from input, so it is safe to put in the SQL.
        if db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]:
            print(f"skipped: {table} (already has data)")
            continue
        try:
            result = load(db, path.read_text(encoding="utf-8-sig"))
            db.commit()
        except CsvFormatError as e:
            db.rollback()
            print(f"failed:  {table} from {filename}: {e}")
            continue
        errors = sum(1 for i in result.issues if i.level == "error")
        warnings = len(result.issues) - errors
        print(
            f"loaded:  {table} from {filename}: {result.created} created, {result.skipped} skipped, "
            f"{result.duplicates_merged} duplicates merged ({errors} errors, {warnings} warnings)"
        )


def seed() -> None:
    data_dir = Path(os.getenv("SEED_DATA_DIR") or DEFAULT_DATA_DIR)
    with closing(connect()) as db:
        init_db(db)
        seed_users(db)
        seed_data(db, data_dir)


if __name__ == "__main__":
    seed()
