from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Activity, Claim, Payment, User
from .normalize import ParsedRow
from .schemas import ActivityOut, ActivityType, ClaimIn, ClaimOut, ImportIssue, ImportResult, PaymentOut

UpsertOutcome = Literal["created", "updated", "unchanged"]


def to_cents(amount: Decimal) -> int:
    return int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def to_out(c: Claim) -> ClaimOut:
    return ClaimOut(
        id=c.id,
        account_id=c.account_id,
        claim_number=c.claim_number,
        patient_ref=c.patient_ref,
        payer_name=c.payer_name,
        date_of_service=c.date_of_service,
        billed_amount=c.billed_amount_cents / 100,
        expected_amount=c.expected_amount_cents / 100,
        denial_date=c.denial_date,
        denial_received_date=c.denial_received_date,
        denial_reason=c.denial_reason,
        status=c.status,
        next_follow_up=c.next_follow_up,
        created_at=c.created_at,
        updated_at=c.updated_at,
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


def upsert_claim(db: Session, account_id: str, claim_number: str, data: ClaimIn) -> tuple[Claim, UpsertOutcome]:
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
    if data.created_at is not None:
        fields["created_at"] = data.created_at

    claim = db.scalar(
        select(Claim).where(Claim.account_id == account_id, Claim.claim_number == claim_number)
    )
    now = datetime.now(timezone.utc)

    if claim is None:
        fields.setdefault("created_at", now.replace(tzinfo=None))
        claim = Claim(account_id=account_id, claim_number=claim_number, updated_at=now, **fields)
        db.add(claim)
        db.flush()
        return claim, "created"

    changed = False
    for name, value in fields.items():
        if getattr(claim, name) != value:
            setattr(claim, name, value)
            changed = True
    if not changed:
        return claim, "unchanged"
    claim.updated_at = now
    db.flush()
    return claim, "updated"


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


def import_rows(db: Session, rows: list[ParsedRow]) -> ImportResult:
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
