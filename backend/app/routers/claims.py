from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..claims.normalize import CsvFormatError, normalize_account_id, normalize_claim_number, parse_claims_csv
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
from ..claims.service import activity_out, import_rows, payment_out, to_out, upsert_claim
from ..database import get_db
from ..models import Activity, Claim, Payment, User
from ..security import get_current_user
from ..uploads import read_csv_upload

router = APIRouter(prefix="/api/claims", tags=["claims"], dependencies=[Depends(get_current_user)])


@router.get("", response_model=list[ClaimOut])
def list_claims(
    status_filter: list[ClaimStatus] | None = Query(
        None, alias="status", description="Only these statuses (repeatable). Omit for all."
    ),
    limit: int = Query(500, ge=1, le=5000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """Claims in priority order: oldest denial_date first; claims without a denial_date last."""
    query = select(Claim)
    if status_filter:
        query = query.where(Claim.status.in_([s.value for s in status_filter]))
    query = query.order_by(
        Claim.denial_date.asc().nulls_last(), Claim.account_id, Claim.claim_number
    )
    return [to_out(c) for c in db.scalars(query.limit(limit).offset(offset))]


@router.put("/import", response_model=ImportResult)
async def import_claims_csv(file: UploadFile, db: Session = Depends(get_db)):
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


@router.put("/{account_id}/{claim_number}", response_model=ClaimOut)
def put_claim(
    account_id: str,
    claim_number: str,
    data: ClaimIn,
    response: Response,
    db: Session = Depends(get_db),
):
    """Create or update one claim. 201 if created, 200 if updated or unchanged."""
    acct, number = normalize_account_id(account_id), normalize_claim_number(claim_number)
    if not acct or not number:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "account_id and claim_number are required")
    claim, outcome = upsert_claim(db, acct, number, data)
    db.commit()
    db.refresh(claim)
    response.status_code = status.HTTP_201_CREATED if outcome == "created" else status.HTTP_200_OK
    return to_out(claim)


# --- single claim: detail, status, payments, activities ----------------------------------

def _get_claim_or_404(db: Session, claim_id: int) -> Claim:
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Claim not found")
    return claim


@router.get("/{claim_id}", response_model=ClaimOut)
def get_claim(claim_id: int, db: Session = Depends(get_db)):
    return to_out(_get_claim_or_404(db, claim_id))


@router.patch("/{claim_id}/status", response_model=ClaimOut)
def update_claim_status(claim_id: int, data: ClaimStatusUpdate, db: Session = Depends(get_db)):
    claim = _get_claim_or_404(db, claim_id)
    if claim.status != data.status.value:
        claim.status = data.status.value
        claim.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(claim)
    return to_out(claim)


@router.get("/{claim_id}/payments", response_model=list[PaymentOut])
def list_claim_payments(claim_id: int, db: Session = Depends(get_db)):
    """Most recent payment first."""
    _get_claim_or_404(db, claim_id)
    payments = db.scalars(
        select(Payment).where(Payment.claim_id == claim_id).order_by(Payment.payment_date.desc(), Payment.id.desc())
    )
    return [payment_out(p) for p in payments]


@router.get("/{claim_id}/activities", response_model=list[ActivityOut])
def list_claim_activities(
    claim_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    """Most recent activity first."""
    _get_claim_or_404(db, claim_id)
    activities = db.scalars(
        select(Activity)
        .where(Activity.claim_id == claim_id)
        .order_by(Activity.activity_date.desc(), Activity.id.desc())
    )
    return [activity_out(a, user) for a in activities]


@router.post("/{claim_id}/activities", response_model=ActivityOut, status_code=status.HTTP_201_CREATED)
def log_activity(
    claim_id: int, data: ActivityCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    _get_claim_or_404(db, claim_id)
    activity = Activity(
        claim_id=claim_id,
        activity_date=data.activity_date or date.today(),
        type=data.type.value,
        author=user.full_name,
        user_id=user.id,
        note=data.note,
    )
    db.add(activity)
    db.commit()
    db.refresh(activity)
    return activity_out(activity, user)
