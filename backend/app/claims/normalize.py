"""Turn raw CSV text into validated ClaimIn objects, collecting errors and warnings per row."""

import csv
import io
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from pydantic import ValidationError

from .schemas import OPEN_STATUSES, ClaimIn

REQUIRED_COLUMNS = (
    "account_id", "claim_number", "patient_ref", "payer_name", "date_of_service",
    "billed_amount", "expected_amount", "denial_date", "denial_received_date",
    "denial_reason", "status", "next_follow_up", "created_at",
)
DATE_COLUMNS = ("date_of_service", "denial_date", "denial_received_date", "next_follow_up")
DATE_FORMATS = ("%Y-%m-%d", "%m/%d/%Y")
DATETIME_FORMATS = ("%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S")
# Dates earlier than this are treated as "no value" placeholders (e.g. 01/01/1900, 1999-01-01).
PLACEHOLDER_BEFORE = date(2000, 1, 1)


def normalize_account_id(raw: str) -> str:
    return raw.strip().upper()


def normalize_claim_number(raw: str) -> str:
    """'  001895285' -> '1895285', '437517a' -> '437517A'."""
    s = "".join(raw.split()).upper()
    return (s.lstrip("0") or "0") if s else ""


def parse_date(raw: str) -> date | None:
    raw = raw.strip()
    if not raw:
        return None
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"unrecognised date '{raw}' (expected YYYY-MM-DD or MM/DD/YYYY)")


def parse_datetime(raw: str) -> datetime | None:
    raw = raw.strip()
    if not raw:
        return None
    for fmt in DATETIME_FORMATS:
        try:
            return datetime.strptime(raw, fmt)
        except ValueError:
            pass
    raise ValueError(f"unrecognised timestamp '{raw}' (expected YYYY-MM-DDTHH:MM)")


def parse_amount(raw: str) -> Decimal | None:
    cleaned = raw.strip().replace("$", "").replace(",", "")
    if not cleaned:
        return None
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        raise ValueError(f"unrecognised amount '{raw.strip()}'") from None


def sanity_warnings(c: ClaimIn) -> list[str]:
    """Plausibility checks: data is still imported, but the user is told."""
    w: list[str] = []
    if c.payer_name is None:
        w.append("payer_name is empty")
    if c.denial_date and c.denial_date < c.date_of_service:
        w.append(f"denial_date {c.denial_date} is before date_of_service {c.date_of_service}")
    if c.denial_date and c.denial_received_date and c.denial_received_date < c.denial_date:
        w.append(f"denial_received_date {c.denial_received_date} is before denial_date {c.denial_date}")
    if c.expected_amount > c.billed_amount:
        w.append("expected_amount is greater than billed_amount")
    if c.status in OPEN_STATUSES and c.next_follow_up is None:
        w.append(f"status is '{c.status.value}' but next_follow_up is empty")
    return w


@dataclass
class ParsedRow:
    line: int
    account_id: str
    claim_number: str
    claim: ClaimIn | None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def label(self) -> str | None:
        if self.account_id and self.claim_number:
            return f"{self.account_id}/{self.claim_number}"
        return None


class CsvFormatError(ValueError):
    pass


def _parse_row(line: int, row: dict[str, str]) -> ParsedRow:
    account_id = normalize_account_id(row["account_id"])
    claim_number = normalize_claim_number(row["claim_number"])
    parsed = ParsedRow(line=line, account_id=account_id, claim_number=claim_number, claim=None)

    if not account_id:
        parsed.errors.append("account_id is required")
    if not claim_number:
        parsed.errors.append("claim_number is required")

    values: dict[str, object] = {
        "patient_ref": row["patient_ref"],
        "payer_name": row["payer_name"],
        "denial_reason": row["denial_reason"],
        "status": row["status"],
    }
    for col in DATE_COLUMNS:
        try:
            d = parse_date(row[col])
        except ValueError as e:
            parsed.errors.append(f"{col}: {e}")
            continue
        if d is not None and d < PLACEHOLDER_BEFORE:
            parsed.warnings.append(f"{col} '{row[col].strip()}' looks like a placeholder; stored as empty")
            d = None
        values[col] = d
    for col in ("billed_amount", "expected_amount"):
        try:
            values[col] = parse_amount(row[col])
        except ValueError as e:
            parsed.errors.append(f"{col}: {e}")
    try:
        values["created_at"] = parse_datetime(row["created_at"])
    except ValueError as e:
        parsed.errors.append(f"created_at: {e}")

    if parsed.errors:
        return parsed
    try:
        parsed.claim = ClaimIn.model_validate(values)
    except ValidationError as e:
        for err in e.errors():
            loc = ".".join(str(p) for p in err["loc"])
            parsed.errors.append(f"{loc}: {err['msg']}")
        return parsed

    parsed.warnings.extend(sanity_warnings(parsed.claim))
    return parsed


def read_csv_rows(text: str, required: tuple[str, ...]) -> list[tuple[int, dict[str, str]]]:
    """Parse CSV text into (line_number, row) pairs with lower-cased headers.

    Raises CsvFormatError if the file is empty or a required column is missing. Blank lines are skipped.
    """
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise CsvFormatError("The file is empty")
    headers = [h.strip().lower() for h in reader.fieldnames]
    missing = [c for c in required if c not in headers]
    if missing:
        raise CsvFormatError(f"Missing required column(s): {', '.join(missing)}")
    reader.fieldnames = headers

    rows: list[tuple[int, dict[str, str]]] = []
    for raw in reader:
        if not any((v or "").strip() for v in raw.values() if isinstance(v, str)):
            continue
        rows.append((reader.line_num, {k: (raw.get(k) or "") for k in required}))
    return rows


def parse_claims_csv(text: str) -> list[ParsedRow]:
    return [_parse_row(line, row) for line, row in read_csv_rows(text, REQUIRED_COLUMNS)]
