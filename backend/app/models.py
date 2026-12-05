from datetime import date, datetime, timezone

from sqlalchemy import Date, DateTime, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(255))
    hashed_password: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class Claim(Base):
    """A denied/at-risk insurance claim. Identified by (account_id, claim_number)."""

    __tablename__ = "claims"
    __table_args__ = (UniqueConstraint("account_id", "claim_number", name="uq_claim_account_number"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[str] = mapped_column(String(32), index=True)
    claim_number: Mapped[str] = mapped_column(String(64), index=True)
    patient_ref: Mapped[str] = mapped_column(String(64))
    payer_name: Mapped[str | None] = mapped_column(String(255))
    date_of_service: Mapped[date] = mapped_column(Date)
    # Money is stored as integer cents to avoid float rounding.
    billed_amount_cents: Mapped[int] = mapped_column(Integer)
    expected_amount_cents: Mapped[int] = mapped_column(Integer)
    denial_date: Mapped[date | None] = mapped_column(Date)
    denial_received_date: Mapped[date | None] = mapped_column(Date)
    denial_reason: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(32), index=True)
    next_follow_up: Mapped[date | None] = mapped_column(Date)
    # created_at comes from the source system (CSV); updated_at is set by this API.
    created_at: Mapped[datetime] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
