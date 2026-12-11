from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, BeforeValidator, Field, field_validator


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


def _match_enum(enum_cls: type[Enum], v: object) -> object:
    """Case/whitespace-insensitive match of a string to an Enum value; anything else is passed through."""
    if isinstance(v, str):
        wanted = " ".join(v.split()).casefold()
        for member in enum_cls:
            if str(member.value).casefold() == wanted:
                return member
    return v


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
        return _match_enum(ClaimStatus, v)


class ClaimOut(BaseModel):
    id: int
    account_id: str
    claim_number: str
    patient_ref: str
    payer_name: str | None
    date_of_service: date
    billed_amount: float
    expected_amount: float
    outstanding: float = Field(description="expected_amount minus the payments received so far")
    denial_date: date | None
    denial_received_date: date | None
    denial_reason: str | None
    status: ClaimStatus
    next_follow_up: date | None
    created_at: datetime
    updated_at: datetime
    reopen_reason: str | None = Field(description="Why the claim was last moved from Denied - Final back to New")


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


REOPEN_REASON_MAX = 1000


class ClaimStatusUpdate(BaseModel):
    """Body of PATCH /api/claims/{id}/status. `reopen_reason` is required when moving Denied - Final -> New."""

    status: ClaimStatus
    reopen_reason: str | None = Field(default=None, max_length=REOPEN_REASON_MAX)

    @field_validator("status", mode="before")
    @classmethod
    def status_case_insensitive(cls, v: object) -> object:
        return _match_enum(ClaimStatus, v)


# --- payments ------------------------------------------------------------------------------

class PaymentOut(BaseModel):
    id: int
    claim_id: int
    payment_date: date
    amount: float
    reference: str


# --- activities ----------------------------------------------------------------------------

class ActivityType(str, Enum):
    CALL = "Call"
    EMAIL = "Email"
    CHAT = "Chat"
    NOTE = "Note"


NOTE_MAX = 5000


def _strip_note(v: object) -> object:
    return v.strip() if isinstance(v, str) else v


def _not_future(v: date) -> date:
    if v > date.today():
        raise ValueError("activity_date cannot be in the future")
    return v


ActivityTypeIn = Annotated[ActivityType, BeforeValidator(lambda v: _match_enum(ActivityType, v))]
ActivityNote = Annotated[str, BeforeValidator(_strip_note), Field(min_length=1, max_length=NOTE_MAX)]
ActivityDate = Annotated[date, AfterValidator(_not_future)]


class ActivityCreate(BaseModel):
    type: ActivityTypeIn
    activity_date: ActivityDate | None = Field(default=None, description="Defaults to today")
    note: ActivityNote


class ActivityUpdate(BaseModel):
    """Correct an entry. Only the fields sent are changed."""

    type: ActivityTypeIn | None = None
    activity_date: ActivityDate | None = None
    note: ActivityNote | None = None


class ActivityOut(BaseModel):
    id: int
    claim_id: int
    activity_date: date
    type: ActivityType
    author: str
    note: str
    created_at: datetime
    edited_at: datetime | None
    editable: bool = Field(description="True if the current user wrote this entry and may correct it")
