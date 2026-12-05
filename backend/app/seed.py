"""Create demo users. Safe to run repeatedly: existing users are left alone.

Usage (from backend/):  .venv/bin/python -m app.seed
"""
from sqlalchemy import select

from .database import Base, SessionLocal, engine
from .models import User
from .security import hash_password

DEMO_USERS = [
    {"email": "alice.white@crm.com", "full_name": "Alice White", "password": "test@123"},
]


def seed() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        for u in DEMO_USERS:
            if db.scalar(select(User).where(User.email == u["email"])):
                print(f"exists:  {u['email']}")
                continue
            db.add(User(email=u["email"], full_name=u["full_name"], hashed_password=hash_password(u["password"])))
            print(f"created: {u['email']}")
        db.commit()


if __name__ == "__main__":
    seed()
