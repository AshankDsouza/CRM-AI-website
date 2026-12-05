from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ClaimStatus(str, Enum):
    NEW = "New"
    IN_REVIEW = "In Review"
    APPEALED = "Appealed"
    PAID = "Paid"
    DENIED_FINAL = "Denied - Final"


OPEN_STATUSES = {ClaimStatus.NEW, ClaimStatus.IN_REVIEW, ClaimStatus.APPEALED}

Money = Decimal


def _clean(value: object) -> object:
    """Trim and collapse internal whitespace; blank strings become None."""
    if isinstance(value, str):
        value = " ".join(value.split())
        return value or None
    return value


class ClaimIn(BaseModel):
    """Body of PUT /api/claims/{account_id}/{claim_number}. Also used to validate CSV rows."""

    patient_ref: str = Field(min_length=1, max_length=64)
    payer_name: str | None = Field(default=None, max_length=255)
    date_of_service: date
    billed_amount: Money = Field(ge=0, max_digits=12, decimal_places=2)
    expected_amount: Money = Field(ge=0, max_digits=12, decimal_places=2)
    denial_date: date | None = None
    denial_received_date: date | None = None
    denial_reason: str | None = Field(default=None, max_length=255)
    status: ClaimStatus
    next_follow_up: date | None = None
    created_at: datetime | None = None

    @field_validator("patient_ref", "payer_name", "denial_reason", mode="before")
    @classmethod
    def clean_text(cls, v: object) -> object:
        return _clean(v)

    @field_validator("payer_name")
    @classmethod
    def fix_shouting_case(cls, v: str | None) -> str | None:
        # "BLUEBONNET EMPLOYEE HEALTH" -> "Bluebonnet Employee Health"
        return v.title() if v and v.isupper() else v

    @field_validator("status", mode="before")
    @classmethod
    def status_case_insensitive(cls, v: object) -> object:
        if isinstance(v, str):
            wanted = " ".join(v.split()).casefold()
            for s in ClaimStatus:
                if s.value.casefold() == wanted:
                    return s
        return v


class ClaimOut(BaseModel):
    id: int
    account_id: str
    claim_number: str
    patient_ref: str
    payer_name: str | None
    date_of_service: date
    billed_amount: float
    expected_amount: float
    denial_date: date | None
    denial_received_date: date | None
    denial_reason: str | None
    status: ClaimStatus
    next_follow_up: date | None
    created_at: datetime
    updated_at: datetime


class ImportIssue(BaseModel):
    line: int
    claim: str | None
    level: Literal["error", "warning"]
    message: str


class ImportResult(BaseModel):
    total_rows: int
    created: int
    updated: int
    unchanged: int
    skipped: int
    duplicates_merged: int
    issues: list[ImportIssue]
