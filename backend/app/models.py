from datetime import date, datetime, timezone

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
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


class Payment(Base):
    """A payment received against a claim. `reference` is the payer's unique payment id."""

    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id", ondelete="CASCADE"), index=True)
    payment_date: Mapped[date] = mapped_column(Date)
    amount_cents: Mapped[int] = mapped_column(Integer)
    reference: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class Activity(Base):
    """Work logged on a claim: a call, email, chat or note."""

    __tablename__ = "activities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id", ondelete="CASCADE"), index=True)
    activity_date: Mapped[date] = mapped_column(Date)
    type: Mapped[str] = mapped_column(String(16))
    # Display name. For entries logged in the app, user_id links to the analyst who wrote it;
    # imported entries have no user_id and are read-only.
    author: Mapped[str] = mapped_column(String(255))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    note: Mapped[str] = mapped_column(Text)
    # Makes CSV re-imports idempotent: a hash of the row's content. NULL for entries made in the app.
    import_key: Mapped[str | None] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Account(Base):
    """A hospital (client account). Claims reference it by account_id."""

    __tablename__ = "accounts"

    account_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    hospital_name: Mapped[str] = mapped_column(String(255))
    city: Mapped[str | None] = mapped_column(String(128))
    state: Mapped[str | None] = mapped_column(String(32))


class ClaimSummary(Base):
    """Cached AI summary of a claim. Regenerated when the de-identified input (or model/prompt) changes."""

    __tablename__ = "claim_summaries"

    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id", ondelete="CASCADE"), primary_key=True)
    input_hash: Mapped[str] = mapped_column(String(64))
    model: Mapped[str] = mapped_column(String(255))
    summary: Mapped[str] = mapped_column(Text)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class PaymentsNarrative(Base):
    """Cached AI narrative of the payments dashboard, keyed by a hash of exactly what the model was given."""

    __tablename__ = "payments_narratives"

    input_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    model: Mapped[str] = mapped_column(String(255))
    narrative: Mapped[str] = mapped_column(Text)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
