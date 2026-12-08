"""Recovered-money dashboard: filtering and aggregation of payments."""

import sqlite3
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from ..database import utcnow
from ..models import Payment

from .schemas import (
    HospitalOption,
    HospitalTotal,
    PayerTotal,
    PaymentFilterOptions,
    PaymentRow,
    PaymentsSummary,
    PeriodTotal,
    TimeBucket,
    Total,
)

# Ranges up to this many days are bucketed by week, longer ones by month.
WEEKLY_MAX_DAYS = 92


@dataclass(frozen=True)
class PaymentFilters:
    start: date | None = None
    end: date | None = None
    account_id: str | None = None
    payer: str | None = None

    def with_dates(self, start: date | None, end: date | None) -> "PaymentFilters":
        return PaymentFilters(start, end, self.account_id, self.payer)


def normalize_reference(raw: str) -> str:
    """The payer's payment id: " pmt-243161" -> "PMT-243161"."""
    return "".join(raw.split()).upper()


def upsert_payment(
    db: sqlite3.Connection, reference: str, claim_id: int, payment_date: date, amount_cents: int
) -> tuple[Payment, Literal["created", "updated", "unchanged"]]:
    """Create the payment, or overwrite it if a payment with this reference exists. Does not commit."""
    row = db.execute("SELECT * FROM payments WHERE reference = ?", (reference,)).fetchone()
    if row is None:
        new = db.execute(
            """
            INSERT INTO payments (claim_id, payment_date, amount_cents, reference, created_at)
            VALUES (?, ?, ?, ?, ?)
            RETURNING *
            """,
            (claim_id, payment_date, amount_cents, reference, utcnow()),
        ).fetchone()
        return Payment(**new), "created"
    existing = Payment(**row)
    if (existing.claim_id, existing.payment_date, existing.amount_cents) == (claim_id, payment_date, amount_cents):
        return existing, "unchanged"
    updated = db.execute(
        "UPDATE payments SET claim_id = ?, payment_date = ?, amount_cents = ? WHERE id = ? RETURNING *",
        (claim_id, payment_date, amount_cents, existing.id),
    ).fetchone()
    return Payment(**updated), "updated"


# A filter left as NULL matches everything: "(:start IS NULL OR ...)".
QUERY_PAYMENTS = """
SELECT
    p.id, p.payment_date, p.amount_cents, p.reference,
    c.id AS claim_id, c.claim_number, c.account_id, c.payer_name,
    a.hospital_name
FROM payments AS p
JOIN claims AS c ON c.id = p.claim_id
LEFT JOIN accounts AS a ON a.account_id = c.account_id
WHERE (:start IS NULL OR p.payment_date >= :start)
  AND (:end IS NULL OR p.payment_date <= :end)
  AND (:account_id IS NULL OR c.account_id = :account_id)
  AND (:payer IS NULL OR c.payer_name = :payer)
ORDER BY p.payment_date DESC, p.id DESC
"""


def query_payments(db: sqlite3.Connection, f: PaymentFilters) -> list[PaymentRow]:
    """Payments matching the filters, newest first."""
    rows = db.execute(QUERY_PAYMENTS, {"start": f.start, "end": f.end, "account_id": f.account_id, "payer": f.payer})
    return [
        PaymentRow(
            id=r["id"], payment_date=r["payment_date"], amount=r["amount_cents"] / 100, reference=r["reference"],
            claim_id=r["claim_id"], claim_number=r["claim_number"], account_id=r["account_id"],
            hospital_name=r["hospital_name"], payer_name=r["payer_name"],
        )
        for r in rows
    ]


def _cents(amount: float) -> int:
    return round(amount * 100)


def _total(rows: list[PaymentRow]) -> tuple[float, int]:
    return sum(_cents(r.amount) for r in rows) / 100, len(rows)


def _month_bounds(d: date) -> tuple[date, date]:
    start = d.replace(day=1)
    next_month = (start + timedelta(days=32)).replace(day=1)
    return start, next_month - timedelta(days=1)


def _buckets(rows: list[PaymentRow], start: date, end: date) -> tuple[str, list[TimeBucket]]:
    """Contiguous buckets covering [start, end] (empty periods included), clipped to the range."""
    granularity = "week" if (end - start).days < WEEKLY_MAX_DAYS else "month"
    periods: list[tuple[date, date]] = []
    cursor = start
    while cursor <= end:
        if granularity == "week":
            period_end = cursor + timedelta(days=6 - cursor.weekday())  # through Sunday
        else:
            period_end = _month_bounds(cursor)[1]
        period_end = min(period_end, end)
        periods.append((cursor, period_end))
        cursor = period_end + timedelta(days=1)

    sums: dict[date, list[int]] = {p[0]: [0, 0] for p in periods}
    for r in rows:
        for p_start, p_end in periods:
            if p_start <= r.payment_date <= p_end:
                sums[p_start][0] += _cents(r.amount)
                sums[p_start][1] += 1
                break
    return granularity, [
        TimeBucket(start=s, end=e, total=sums[s][0] / 100, count=sums[s][1]) for s, e in periods
    ]


def summarize(db: sqlite3.Connection, f: PaymentFilters, as_of: date) -> PaymentsSummary:
    rows = query_payments(db, f)
    total, count = _total(rows)

    # "This month" is month-to-date as of `as_of`; it honours hospital/payer filters but not the date range.
    month_start, _ = _month_bounds(as_of)
    this_month_rows = query_payments(db, f.with_dates(month_start, as_of))
    last_start, last_end = _month_bounds(month_start - timedelta(days=1))
    last_month_rows = query_payments(db, f.with_dates(last_start, last_end))

    if rows:
        span_start = f.start or min(r.payment_date for r in rows)
        span_end = f.end or max(r.payment_date for r in rows)
        granularity, over_time = _buckets(rows, span_start, span_end)
    elif f.start and f.end:
        granularity, over_time = _buckets(rows, f.start, f.end)
    else:
        granularity, over_time = "month", []

    by_hospital: dict[str, list] = defaultdict(lambda: [None, 0, 0])
    by_payer: dict[str | None, list[int]] = defaultdict(lambda: [0, 0])
    for r in rows:
        h = by_hospital[r.account_id]
        h[0], h[1], h[2] = r.hospital_name, h[1] + _cents(r.amount), h[2] + 1
        p = by_payer[r.payer_name]
        p[0], p[1] = p[0] + _cents(r.amount), p[1] + 1

    return PaymentsSummary(
        start=f.start,
        end=f.end,
        range=Total(total=total, count=count),
        this_month=PeriodTotal(start=month_start, end=as_of, total=_total(this_month_rows)[0],
                               count=len(this_month_rows)),
        last_month=PeriodTotal(start=last_start, end=last_end, total=_total(last_month_rows)[0],
                               count=len(last_month_rows)),
        granularity=granularity,
        over_time=over_time,
        by_hospital=sorted(
            (HospitalTotal(account_id=a, hospital_name=v[0], total=v[1] / 100, count=v[2])
             for a, v in by_hospital.items()),
            key=lambda h: (-h.total, h.account_id),
        ),
        by_payer=sorted(
            (PayerTotal(payer_name=k, total=v[0] / 100, count=v[1]) for k, v in by_payer.items()),
            key=lambda p: (-p.total, p.payer_name or "~"),
        ),
    )


def filter_options(db: sqlite3.Connection) -> PaymentFilterOptions:
    """Hospitals = known accounts plus any account ids seen on claims; payers = distinct claim payers."""
    names = {r["account_id"]: r["hospital_name"] for r in db.execute("SELECT account_id, hospital_name FROM accounts")}
    claim_accounts = {r[0] for r in db.execute("SELECT DISTINCT account_id FROM claims")}
    hospitals = [HospitalOption(account_id=a, hospital_name=names.get(a)) for a in sorted(names.keys() | claim_accounts)]
    payers = sorted(r[0] for r in db.execute("SELECT DISTINCT payer_name FROM claims WHERE payer_name IS NOT NULL"))
    return PaymentFilterOptions(hospitals=hospitals, payers=payers)
