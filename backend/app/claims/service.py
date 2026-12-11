import sqlite3
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from ..database import utcnow
from ..models import Activity, Claim, Payment, User
from .normalize import ParsedRow
from .schemas import ActivityOut, ActivityType, ClaimIn, ClaimOut, ImportIssue, ImportResult, PaymentOut

UpsertOutcome = Literal["created", "updated", "unchanged"]


def to_cents(amount: Decimal) -> int:
    return int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def paid_cents(db: sqlite3.Connection, claim_id: int) -> int:
    """Total of the payments received for one claim (0 if none)."""
    return db.execute(
        "SELECT COALESCE(SUM(amount_cents), 0) FROM payments WHERE claim_id = ?", (claim_id,)
    ).fetchone()[0]


def to_out(c: Claim, paid: int) -> ClaimOut:
    """`paid` is the claim's total payments in cents (see paid_cents)."""
    return ClaimOut(
        id=c.id,
        account_id=c.account_id,
        claim_number=c.claim_number,
        patient_ref=c.patient_ref,
        payer_name=c.payer_name,
        date_of_service=c.date_of_service,
        billed_amount=c.billed_amount_cents / 100,
        expected_amount=c.expected_amount_cents / 100,
        outstanding=(c.expected_amount_cents - paid) / 100,
        denial_date=c.denial_date,
        denial_received_date=c.denial_received_date,
        denial_reason=c.denial_reason,
        status=c.status,
        next_follow_up=c.next_follow_up,
        created_at=c.created_at,
        updated_at=c.updated_at,
        reopen_reason=c.reopen_reason,
    )


def payment_out(p: Payment) -> PaymentOut:
    return PaymentOut(id=p.id, claim_id=p.claim_id, payment_date=p.payment_date,
                      amount=p.amount_cents / 100, reference=p.reference)


def activity_out(a: Activity, viewer: User) -> ActivityOut:
    return ActivityOut(
        id=a.id, claim_id=a.claim_id, activity_date=a.activity_date, type=ActivityType(a.type),
        author=a.author, note=a.note, created_at=a.created_at, edited_at=a.edited_at,
        editable=a.user_id is not None and a.user_id == viewer.id,
    )


INSERT_CLAIM = """
INSERT INTO claims (
    account_id, claim_number, patient_ref, payer_name, date_of_service,
    billed_amount_cents, expected_amount_cents, denial_date, denial_received_date,
    denial_reason, status, next_follow_up, created_at, updated_at
) VALUES (
    :account_id, :claim_number, :patient_ref, :payer_name, :date_of_service,
    :billed_amount_cents, :expected_amount_cents, :denial_date, :denial_received_date,
    :denial_reason, :status, :next_follow_up, :created_at, :updated_at
)
RETURNING *
"""

# created_at is only replaced when the new version has one.
UPDATE_CLAIM = """
UPDATE claims SET
    patient_ref = :patient_ref,
    payer_name = :payer_name,
    date_of_service = :date_of_service,
    billed_amount_cents = :billed_amount_cents,
    expected_amount_cents = :expected_amount_cents,
    denial_date = :denial_date,
    denial_received_date = :denial_received_date,
    denial_reason = :denial_reason,
    status = :status,
    next_follow_up = :next_follow_up,
    created_at = COALESCE(:created_at, created_at),
    updated_at = :updated_at
WHERE id = :id
RETURNING *
"""


def upsert_claim(
    db: sqlite3.Connection, account_id: str, claim_number: str, data: ClaimIn
) -> tuple[Claim, UpsertOutcome]:
    """Create the claim, or overwrite it if (account_id, claim_number) exists. Does not commit."""
    fields: dict[str, object] = {
        "patient_ref": data.patient_ref,
        "payer_name": data.payer_name,
        "date_of_service": data.date_of_service,
        "billed_amount_cents": to_cents(data.billed_amount),
        "expected_amount_cents": to_cents(data.expected_amount),
        "denial_date": data.denial_date,
        "denial_received_date": data.denial_received_date,
        "denial_reason": data.denial_reason,
        "status": data.status.value,
        "next_follow_up": data.next_follow_up,
    }
    now = utcnow()
    row = db.execute(
        "SELECT * FROM claims WHERE account_id = ? AND claim_number = ?", (account_id, claim_number)
    ).fetchone()

    if row is None:
        created_at = data.created_at or now.replace(tzinfo=None)
        new = db.execute(INSERT_CLAIM, {
            **fields, "account_id": account_id, "claim_number": claim_number,
            "created_at": created_at, "updated_at": now,
        }).fetchone()
        return Claim(**new), "created"

    claim = Claim(**row)
    changed = any(getattr(claim, name) != value for name, value in fields.items())
    if data.created_at is not None and claim.created_at != data.created_at:
        changed = True
    if not changed:
        return claim, "unchanged"
    updated = db.execute(UPDATE_CLAIM, {**fields, "id": claim.id, "created_at": data.created_at, "updated_at": now}).fetchone()
    return Claim(**updated), "updated"


def _dedupe(rows: list[ParsedRow], issues: list[ImportIssue]) -> tuple[list[ParsedRow], int]:
    """Same claim more than once in a file: keep the row with the newest created_at (ties: later row)."""
    winners: dict[tuple[str, str], ParsedRow] = {}
    merged = 0
    for row in rows:
        if row.errors or row.claim is None:
            continue
        key = (row.account_id, row.claim_number)
        current = winners.get(key)
        if current is None:
            winners[key] = row
            continue
        merged += 1
        assert current.claim is not None
        old_ts = current.claim.created_at or datetime.min
        new_ts = row.claim.created_at or datetime.min
        keep, drop = (row, current) if new_ts >= old_ts else (current, row)
        winners[key] = keep
        issues.append(ImportIssue(
            line=drop.line, claim=drop.label, level="warning",
            message=f"Duplicate of line {keep.line} in this file; kept line {keep.line} (newer created_at)",
        ))
    keep_ids = {id(r) for r in winners.values()}
    return [r for r in rows if r.errors or id(r) in keep_ids], merged


def import_rows(db: sqlite3.Connection, rows: list[ParsedRow]) -> ImportResult:
    issues: list[ImportIssue] = []
    to_apply, merged = _dedupe(rows, issues)
    counts: dict[UpsertOutcome, int] = {"created": 0, "updated": 0, "unchanged": 0}
    skipped = 0

    for row in to_apply:
        for msg in row.warnings:
            issues.append(ImportIssue(line=row.line, claim=row.label, level="warning", message=msg))
        if row.errors or row.claim is None:
            skipped += 1
            for msg in row.errors:
                issues.append(ImportIssue(line=row.line, claim=row.label, level="error", message=msg))
            continue
        _, outcome = upsert_claim(db, row.account_id, row.claim_number, row.claim)
        counts[outcome] += 1

    issues.sort(key=lambda i: (i.line, i.level))
    return ImportResult(
        total_rows=len(rows),
        created=counts["created"],
        updated=counts["updated"],
        unchanged=counts["unchanged"],
        skipped=skipped,
        duplicates_merged=merged,
        issues=issues,
    )
