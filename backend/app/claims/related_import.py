"""CSV import for payments and activities. Both attach to existing claims by (account_id, claim_number)."""

import hashlib
import re
import sqlite3
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ..database import utcnow
from ..models import Account, Claim, Payment
from .normalize import (
    CsvFormatError,
    normalize_account_id,
    normalize_claim_number,
    parse_amount,
    parse_date,
    read_csv_rows,
)
from .schemas import ActivityType, ImportIssue, ImportResult, _match_enum
from .service import to_cents

PAYMENT_COLUMNS = ("account_id", "claim_number", "payment_date", "amount", "reference")
ACTIVITY_COLUMNS = ("account_id", "claim_number", "activity_date", "type", "author", "note")


class _ClaimLookup:
    def __init__(self, db: sqlite3.Connection) -> None:
        self._db = db
        self._cache: dict[tuple[str, str], Claim | None] = {}

    def get(self, account_id: str, claim_number: str) -> Claim | None:
        key = (account_id, claim_number)
        if key not in self._cache:
            row = self._db.execute(
                "SELECT * FROM claims WHERE account_id = ? AND claim_number = ?", (account_id, claim_number)
            ).fetchone()
            self._cache[key] = Claim(**row) if row else None
        return self._cache[key]


class _Issues:
    def __init__(self) -> None:
        self.items: list[ImportIssue] = []

    def error(self, line: int, label: str | None, msg: str) -> None:
        self.items.append(ImportIssue(line=line, claim=label, level="error", message=msg))

    def warning(self, line: int, label: str | None, msg: str) -> None:
        self.items.append(ImportIssue(line=line, claim=label, level="warning", message=msg))

    def sorted(self) -> list[ImportIssue]:
        return sorted(self.items, key=lambda i: (i.line, i.level))


def _resolve_claim(
    row: dict[str, str], claims: _ClaimLookup, errors: list[str]
) -> tuple[Claim | None, str | None]:
    acct = normalize_account_id(row["account_id"])
    number = normalize_claim_number(row["claim_number"])
    if not acct or not number:
        errors.append("account_id and claim_number are required")
        return None, None
    label = f"{acct}/{number}"
    claim = claims.get(acct, number)
    if claim is None:
        errors.append(f"No claim {label} exists; import the claim first")
    return claim, label


def _required_date(raw: str, column: str, errors: list[str]) -> date | None:
    try:
        d = parse_date(raw)
    except ValueError as e:
        errors.append(f"{column}: {e}")
        return None
    if d is None:
        errors.append(f"{column} is required")
    return d


# --- payments ------------------------------------------------------------------------------

@dataclass
class _PaymentRow:
    line: int
    label: str
    claim_id: int
    payment_date: date
    amount_cents: int
    reference: str


def import_payments_csv(db: sqlite3.Connection, text: str) -> ImportResult:
    rows = read_csv_rows(text, PAYMENT_COLUMNS)
    if not rows:
        raise CsvFormatError("The file has no data rows")
    claims, issues = _ClaimLookup(db), _Issues()
    by_ref: dict[str, _PaymentRow] = {}
    skipped = merged = 0

    for line, row in rows:
        errors: list[str] = []
        claim, label = _resolve_claim(row, claims, errors)
        reference = "".join(row["reference"].split()).upper()  # " pmt-243161" -> "PMT-243161"
        if not reference:
            errors.append("reference is required")
        pay_date = _required_date(row["payment_date"], "payment_date", errors)
        amount: Decimal | None = None
        try:
            amount = parse_amount(row["amount"])
            if amount is None:
                errors.append("amount is required")
            elif amount <= 0:
                errors.append("amount must be greater than 0")
        except ValueError as e:
            errors.append(f"amount: {e}")

        if errors or claim is None or label is None or pay_date is None or amount is None:
            skipped += 1
            for msg in errors:
                issues.error(line, label, msg)
            continue

        current = _PaymentRow(line, label, claim.id, pay_date, to_cents(amount), reference)
        previous = by_ref.get(reference)
        if previous is not None:
            merged += 1
            same = (previous.claim_id, previous.payment_date, previous.amount_cents) == (
                current.claim_id, current.payment_date, current.amount_cents,
            )
            if same:
                issues.warning(line, label, f"Duplicate of line {previous.line} (reference {reference}); ignored")
                continue
            issues.warning(
                line, label,
                f"Reference {reference} is also on line {previous.line} with different details; using this line",
            )
        by_ref[reference] = current

    created = updated = unchanged = 0
    for p in by_ref.values():
        row = db.execute("SELECT * FROM payments WHERE reference = ?", (p.reference,)).fetchone()
        if row is None:
            db.execute(
                "INSERT INTO payments (claim_id, payment_date, amount_cents, reference, created_at) VALUES (?, ?, ?, ?, ?)",
                (p.claim_id, p.payment_date, p.amount_cents, p.reference, utcnow()),
            )
            created += 1
            continue
        existing = Payment(**row)
        if (existing.claim_id, existing.payment_date, existing.amount_cents) == (
            p.claim_id, p.payment_date, p.amount_cents,
        ):
            unchanged += 1
        else:
            db.execute(
                "UPDATE payments SET claim_id = ?, payment_date = ?, amount_cents = ? WHERE id = ?",
                (p.claim_id, p.payment_date, p.amount_cents, existing.id),
            )
            updated += 1

    return ImportResult(total_rows=len(rows), created=created, updated=updated, unchanged=unchanged,
                        skipped=skipped, duplicates_merged=merged, issues=issues.sorted())


# --- activities ----------------------------------------------------------------------------

# Flags rows whose note clearly describes a different kind of activity than its type.
_TYPE_HINTS: tuple[tuple[re.Pattern[str], ActivityType], ...] = (
    (re.compile(r"^\s*emailed\b", re.I), ActivityType.EMAIL),
    (re.compile(r"^\s*(called|left voicemail|spoke with)\b", re.I), ActivityType.CALL),
)


def _type_mismatch(note: str, activity_type: ActivityType) -> ActivityType | None:
    for pattern, expected in _TYPE_HINTS:
        if pattern.search(note):
            return expected if expected != activity_type else None
    return None


def activity_import_key(claim_id: int, d: date, t: ActivityType, author: str, note: str) -> str:
    return hashlib.sha256(f"{claim_id}|{d.isoformat()}|{t.value}|{author}|{note}".encode()).hexdigest()


def import_activities_csv(db: sqlite3.Connection, text: str) -> ImportResult:
    """Activities have no id in the CSV, so a row is identified by a hash of its content.
    Re-importing the same file creates nothing new. Imported entries are read-only in the app."""
    rows = read_csv_rows(text, ACTIVITY_COLUMNS)
    if not rows:
        raise CsvFormatError("The file has no data rows")
    claims, issues = _ClaimLookup(db), _Issues()
    seen: dict[str, int] = {}
    created = unchanged = skipped = merged = 0

    for line, row in rows:
        errors: list[str] = []
        claim, label = _resolve_claim(row, claims, errors)
        act_date = _required_date(row["activity_date"], "activity_date", errors)
        matched = _match_enum(ActivityType, row["type"])
        act_type = matched if isinstance(matched, ActivityType) else None
        if act_type is None:
            errors.append(f"type '{row['type'].strip()}' is not one of Call, Email, Chat, Note")
        author = " ".join(row["author"].split())
        if not author:
            errors.append("author is required")
        note = row["note"].strip()
        if not note:
            errors.append("note is required")

        if errors or claim is None or act_date is None or act_type is None:
            skipped += 1
            for msg in errors:
                issues.error(line, label, msg)
            continue

        key = activity_import_key(claim.id, act_date, act_type, author, note)
        if key in seen:
            merged += 1
            issues.warning(line, label, f"Exact duplicate of line {seen[key]}; ignored")
            continue
        seen[key] = line

        expected = _type_mismatch(note, act_type)
        if expected is not None:
            issues.warning(line, label, f"type is '{act_type.value}' but the note reads like {expected.value.lower()}")

        if db.execute("SELECT 1 FROM activities WHERE import_key = ?", (key,)).fetchone():
            unchanged += 1
            continue
        db.execute(
            """
            INSERT INTO activities (claim_id, activity_date, type, author, user_id, note, import_key, created_at)
            VALUES (?, ?, ?, ?, NULL, ?, ?, ?)
            """,
            (claim.id, act_date, act_type.value, author, note, key, utcnow()),
        )
        created += 1

    return ImportResult(total_rows=len(rows), created=created, updated=0, unchanged=unchanged,
                        skipped=skipped, duplicates_merged=merged, issues=issues.sorted())


# --- accounts (hospitals) ------------------------------------------------------------------

ACCOUNT_COLUMNS = ("account_id", "hospital_name", "city", "state")


def import_accounts_csv(db: sqlite3.Connection, text: str) -> ImportResult:
    """Upsert hospitals by account_id."""
    rows = read_csv_rows(text, ACCOUNT_COLUMNS)
    if not rows:
        raise CsvFormatError("The file has no data rows")
    issues = _Issues()
    latest: dict[str, tuple[int, str, str | None, str | None]] = {}
    skipped = merged = 0

    for line, row in rows:
        acct = normalize_account_id(row["account_id"])
        name = " ".join(row["hospital_name"].split())
        city = " ".join(row["city"].split()) or None
        state = "".join(row["state"].split()).upper() or None
        errors = [m for ok, m in ((acct, "account_id is required"), (name, "hospital_name is required")) if not ok]
        if errors:
            skipped += 1
            for msg in errors:
                issues.error(line, acct or None, msg)
            continue
        if acct in latest:
            merged += 1
            issues.warning(line, acct, f"account_id also on line {latest[acct][0]}; using this line")
        latest[acct] = (line, name, city, state)

    created = updated = unchanged = 0
    for acct, (_, name, city, state) in latest.items():
        row = db.execute("SELECT * FROM accounts WHERE account_id = ?", (acct,)).fetchone()
        if row is None:
            db.execute(
                "INSERT INTO accounts (account_id, hospital_name, city, state) VALUES (?, ?, ?, ?)",
                (acct, name, city, state),
            )
            created += 1
            continue
        existing = Account(**row)
        if (existing.hospital_name, existing.city, existing.state) == (name, city, state):
            unchanged += 1
        else:
            db.execute(
                "UPDATE accounts SET hospital_name = ?, city = ?, state = ? WHERE account_id = ?",
                (name, city, state, acct),
            )
            updated += 1
    return ImportResult(total_rows=len(rows), created=created, updated=updated, unchanged=unchanged,
                        skipped=skipped, duplicates_merged=merged, issues=issues.sorted())
