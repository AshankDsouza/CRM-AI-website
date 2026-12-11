"""One plain dataclass per table, so the rest of the code can write claim.status instead of row["status"].

Field names match the column names in schema.sql, so a row from `SELECT * FROM claims` becomes a
Claim with `Claim(**row)`. Dates and datetimes arrive already parsed (see database.py).
"""

from dataclasses import dataclass
from datetime import date, datetime


@dataclass
class User:
    id: int
    email: str
    full_name: str
    hashed_password: str
    created_at: datetime


@dataclass
class Account:
    account_id: str
    hospital_name: str
    city: str | None
    state: str | None


@dataclass
class Claim:
    id: int
    account_id: str
    claim_number: str
    patient_ref: str
    payer_name: str | None
    date_of_service: date
    billed_amount_cents: int
    expected_amount_cents: int
    denial_date: date | None
    denial_received_date: date | None
    denial_reason: str | None
    status: str
    next_follow_up: date | None
    created_at: datetime
    updated_at: datetime
    reopen_reason: str | None = None


@dataclass
class Payment:
    id: int
    claim_id: int
    payment_date: date
    amount_cents: int
    reference: str
    created_at: datetime


@dataclass
class Activity:
    id: int
    claim_id: int
    activity_date: date
    type: str
    author: str
    user_id: int | None
    note: str
    import_key: str | None
    created_at: datetime
    edited_at: datetime | None


@dataclass
class ClaimSummary:
    claim_id: int
    input_hash: str
    model: str
    summary: str
    generated_at: datetime


@dataclass
class PaymentsNarrative:
    input_hash: str
    model: str
    narrative: str
    generated_at: datetime
