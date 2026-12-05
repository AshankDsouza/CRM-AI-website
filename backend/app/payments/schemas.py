from datetime import date
from typing import Literal

from pydantic import BaseModel


class AccountOut(BaseModel):
    account_id: str
    hospital_name: str
    city: str | None
    state: str | None


class PaymentRow(BaseModel):
    """A payment with the claim/hospital context the dashboard needs."""

    id: int
    payment_date: date
    amount: float
    reference: str
    claim_id: int
    claim_number: str
    account_id: str
    hospital_name: str | None
    payer_name: str | None


class Total(BaseModel):
    total: float
    count: int


class PeriodTotal(Total):
    start: date
    end: date


class TimeBucket(PeriodTotal):
    pass


class HospitalTotal(Total):
    account_id: str
    hospital_name: str | None


class PayerTotal(Total):
    payer_name: str | None


class PaymentsSummary(BaseModel):
    start: date | None
    end: date | None
    range: Total
    this_month: PeriodTotal
    last_month: PeriodTotal
    granularity: Literal["week", "month"]
    over_time: list[TimeBucket]
    by_hospital: list[HospitalTotal]
    by_payer: list[PayerTotal]


class HospitalOption(BaseModel):
    account_id: str
    hospital_name: str | None


class PaymentFilterOptions(BaseModel):
    hospitals: list[HospitalOption]
    payers: list[str]
