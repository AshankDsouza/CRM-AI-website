import sqlite3
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Response, UploadFile, status

from ..claims.normalize import CsvFormatError, parse_claims_csv
from ..claims.schemas import (
    ActivityCreate,
    ActivityOut,
    ClaimIn,
    ClaimOut,
    ClaimStatus,
    ClaimStatusUpdate,
    ImportResult,
    PaymentOut,
)
from ..claims.service import activity_out, import_rows, paid_cents, payment_out, to_out, upsert_claim
from ..database import get_db, utcnow
from ..models import Activity, Claim, Payment, User
from ..security import get_current_user
from ..uploads import read_csv_upload
from ..validation import ValidClaim, json_body_docs, valid_claim

router = APIRouter(prefix="/api/claims", tags=["claims"], dependencies=[Depends(get_current_user)])


# The work queue. `paid` adds up each claim's payments (claims with no payments get 0 via LEFT JOIN +
# COALESCE). The appeal window runs from denial_received_date, so the oldest received date has the fewest
# days left; ties go to the most money still owed.
LIST_CLAIMS = """
SELECT claims.*, COALESCE(paid.cents, 0) AS paid_cents
FROM claims
LEFT JOIN (
    SELECT claim_id, SUM(amount_cents) AS cents
    FROM payments
    GROUP BY claim_id
) AS paid ON paid.claim_id = claims.id
ORDER BY
    claims.denial_received_date ASC NULLS LAST,
    claims.expected_amount_cents - COALESCE(paid.cents, 0) DESC,
    claims.account_id,
    claims.claim_number
LIMIT :limit OFFSET :offset
"""


@router.get("", response_model=list[ClaimOut])
def list_claims(
    limit: int = Query(500, ge=1, le=5000),
    offset: int = Query(0, ge=0),
    db: sqlite3.Connection = Depends(get_db),
):
    """Claims in priority order: fewest days left to appeal first, then the most money still owed.
    Claims without a denial_received_date come last."""
    out = []
    for row in db.execute(LIST_CLAIMS, {"limit": limit, "offset": offset}):
        columns = dict(row)
        paid = columns.pop("paid_cents")
        out.append(to_out(Claim(**columns), paid))
    return out


@router.put("/import", response_model=ImportResult)
async def import_claims_csv(file: UploadFile, db: sqlite3.Connection = Depends(get_db)):
    """Upload a CSV; every valid row is created or updated (idempotent: re-uploading changes nothing)."""
    text = await read_csv_upload(file)
    try:
        rows = parse_claims_csv(text)
    except CsvFormatError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e)) from None
    if not rows:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The file has no data rows")

    try:
        result = import_rows(db, rows)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return result


@router.put("/{account_id}/{claim_number}", response_model=ClaimOut, openapi_extra=json_body_docs(ClaimIn))
def put_claim(
    account_id: str,
    claim_number: str,
    response: Response,
    claim_in: ValidClaim = Depends(valid_claim),
    db: sqlite3.Connection = Depends(get_db),
):
    """Create or update one claim. 201 if created, 200 if updated or unchanged.
    400 if the body breaks a validation rule (see app/validation.py)."""
    claim, outcome = upsert_claim(db, claim_in.account_id, claim_in.claim_number, claim_in.data)
    db.commit()
    response.status_code = status.HTTP_201_CREATED if outcome == "created" else status.HTTP_200_OK
    return to_out(claim, paid_cents(db, claim.id))


# --- single claim: detail, status, payments, activities ----------------------------------

def _get_claim_or_404(db: sqlite3.Connection, claim_id: int) -> Claim:
    row = db.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Claim not found")
    return Claim(**row)


@router.get("/{claim_id}", response_model=ClaimOut)
def get_claim(claim_id: int, db: sqlite3.Connection = Depends(get_db)):
    claim = _get_claim_or_404(db, claim_id)
    return to_out(claim, paid_cents(db, claim.id))


def _status_change_error(current: str, wanted: ClaimStatus) -> str | None:
    """Why an analyst may not move a claim from `current` to `wanted`, or None if they may.

    - Paid is never set by hand: a claim becomes Paid only when its payments cover the expected amount.
    - A Denied - Final claim can only be reopened, i.e. moved to New (with a reason)...
    - ...and New can only be reached that way.
    Hospital resends (PUT /api/claims/{account_id}/{claim_number}) overwrite the claim and skip these rules.
    """
    if wanted == ClaimStatus.PAID:
        return "A claim cannot be set to Paid by hand; it becomes Paid when its payments cover the expected amount"
    if current == ClaimStatus.DENIED_FINAL.value and wanted != ClaimStatus.NEW:
        return "A Denied - Final claim can only be reopened by moving it to New"
    if wanted == ClaimStatus.NEW and current != ClaimStatus.DENIED_FINAL.value:
        return "Only a Denied - Final claim can be moved to New"
    return None


@router.patch("/{claim_id}/status", response_model=ClaimOut)
def update_claim_status(claim_id: int, data: ClaimStatusUpdate, db: sqlite3.Connection = Depends(get_db)):
    """Change a claim's status by hand. 400 if the change is not allowed (see _status_change_error), or if a
    Denied - Final -> New reopening has no reopen_reason. The reason is saved on the claim."""
    claim = _get_claim_or_404(db, claim_id)
    if claim.status == data.status.value and data.status != ClaimStatus.PAID:  # nothing to change
        return to_out(claim, paid_cents(db, claim.id))
    if error := _status_change_error(claim.status, data.status):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, error)

    if data.status == ClaimStatus.NEW:  # reopening a Denied - Final claim
        reason = " ".join((data.reopen_reason or "").split())
        if not reason:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "reopen_reason is required to reopen a Denied - Final claim")
        row = db.execute(
            "UPDATE claims SET status = ?, reopen_reason = ?, updated_at = ? WHERE id = ? RETURNING *",
            (data.status.value, reason, utcnow(), claim_id),
        ).fetchone()
    else:
        row = db.execute(
            "UPDATE claims SET status = ?, updated_at = ? WHERE id = ? RETURNING *",
            (data.status.value, utcnow(), claim_id),
        ).fetchone()
    db.commit()
    return to_out(Claim(**row), paid_cents(db, claim_id))


@router.get("/{claim_id}/payments", response_model=list[PaymentOut])
def list_claim_payments(claim_id: int, db: sqlite3.Connection = Depends(get_db)):
    """Most recent payment first."""
    _get_claim_or_404(db, claim_id)
    rows = db.execute(
        "SELECT * FROM payments WHERE claim_id = ? ORDER BY payment_date DESC, id DESC", (claim_id,)
    )
    return [payment_out(Payment(**row)) for row in rows]


@router.get("/{claim_id}/activities", response_model=list[ActivityOut])
def list_claim_activities(
    claim_id: int, db: sqlite3.Connection = Depends(get_db), user: User = Depends(get_current_user)
):
    """Most recent activity first."""
    _get_claim_or_404(db, claim_id)
    rows = db.execute(
        "SELECT * FROM activities WHERE claim_id = ? ORDER BY activity_date DESC, id DESC", (claim_id,)
    )
    return [activity_out(Activity(**row), user) for row in rows]


@router.post("/{claim_id}/activities", response_model=ActivityOut, status_code=status.HTTP_201_CREATED)
def log_activity(
    claim_id: int,
    data: ActivityCreate,
    db: sqlite3.Connection = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _get_claim_or_404(db, claim_id)
    row = db.execute(
        """
        INSERT INTO activities (claim_id, activity_date, type, author, user_id, note, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        RETURNING *
        """,
        (claim_id, data.activity_date or date.today(), data.type.value, user.full_name, user.id, data.note, utcnow()),
    ).fetchone()
    db.commit()
    return activity_out(Activity(**row), user)
