from fastapi import APIRouter, Depends, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..claims.normalize import CsvFormatError, normalize_account_id, normalize_claim_number, parse_claims_csv
from ..claims.schemas import ClaimIn, ClaimOut, ImportResult
from ..claims.service import import_rows, to_out, upsert_claim
from ..database import get_db
from ..models import Claim
from ..security import get_current_user

MAX_UPLOAD_BYTES = 5 * 1024 * 1024

router = APIRouter(prefix="/api/claims", tags=["claims"], dependencies=[Depends(get_current_user)])


@router.get("", response_model=list[ClaimOut])
def list_claims(
    limit: int = Query(500, ge=1, le=5000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    claims = db.scalars(
        select(Claim).order_by(Claim.account_id, Claim.claim_number).limit(limit).offset(offset)
    )
    return [to_out(c) for c in claims]


@router.put("/import", response_model=ImportResult)
async def import_claims_csv(file: UploadFile, db: Session = Depends(get_db)):
    """Upload a CSV; every valid row is created or updated (idempotent: re-uploading changes nothing)."""
    raw = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "File is larger than 5 MB")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "File must be UTF-8 encoded CSV") from None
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
