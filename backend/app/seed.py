"""Initialise the database: demo users, then sample data from the CSV files in data/.

Safe to run repeatedly:
  - existing users are left alone;
  - each table is loaded from its CSV only while that table is still empty, so restarting never
    overwrites changes made in the app (e.g. a claim's status).

Usage (from backend/):  .venv/bin/python -m app.seed
The CSV folder defaults to <repo>/data; set SEED_DATA_DIR to use another one (Docker mounts it at /seed-data).
"""
import os
from collections.abc import Callable
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .claims.normalize import CsvFormatError, parse_claims_csv
from .claims.related_import import import_accounts_csv, import_activities_csv, import_payments_csv
from .claims.schemas import ImportResult
from .claims.service import import_rows
from .database import Base, SessionLocal, engine
from .models import Account, Activity, Claim, Payment, User
from .security import hash_password

DEMO_USERS = [
    {"email": "alice.white@crm.com", "full_name": "Alice White", "password": "test@123"},
]

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def _import_claims(db: Session, text: str) -> ImportResult:
    return import_rows(db, parse_claims_csv(text))


# Order matters: payments and activities attach to existing claims.
SEED_FILES: list[tuple[str, type, Callable[[Session, str], ImportResult]]] = [
    ("accounts.csv", Account, import_accounts_csv),
    ("claims.csv", Claim, _import_claims),
    ("payments.csv", Payment, import_payments_csv),
    ("activities.csv", Activity, import_activities_csv),
]


def seed_users(db: Session) -> None:
    for u in DEMO_USERS:
        if db.scalar(select(User).where(User.email == u["email"])):
            print(f"exists:  {u['email']}")
            continue
        db.add(User(email=u["email"], full_name=u["full_name"], hashed_password=hash_password(u["password"])))
        print(f"created: {u['email']}")
    db.commit()


def seed_data(db: Session, data_dir: Path) -> None:
    if not data_dir.is_dir():
        print(f"no data folder at {data_dir}: skipping sample data")
        return
    for filename, model, load in SEED_FILES:
        path = data_dir / filename
        table = model.__tablename__
        if not path.is_file():
            print(f"skipped: {table} ({filename} not found)")
            continue
        if db.scalar(select(func.count()).select_from(model)):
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
    Base.metadata.create_all(bind=engine)
    data_dir = Path(os.getenv("SEED_DATA_DIR") or DEFAULT_DATA_DIR)
    with SessionLocal() as db:
        seed_users(db)
        seed_data(db, data_dir)


if __name__ == "__main__":
    seed()
