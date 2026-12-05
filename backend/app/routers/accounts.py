from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..claims.normalize import CsvFormatError
from ..claims.related_import import import_accounts_csv
from ..claims.schemas import ImportResult
from ..database import get_db
from ..models import Account
from ..payments.schemas import AccountOut
from ..security import get_current_user
from ..uploads import read_csv_upload

router = APIRouter(prefix="/api/accounts", tags=["accounts"], dependencies=[Depends(get_current_user)])


@router.get("", response_model=list[AccountOut])
def list_accounts(db: Session = Depends(get_db)):
    return [AccountOut(account_id=a.account_id, hospital_name=a.hospital_name, city=a.city, state=a.state)
            for a in db.scalars(select(Account).order_by(Account.account_id))]


@router.put("/import", response_model=ImportResult)
async def import_accounts(file: UploadFile, db: Session = Depends(get_db)):
    """Upload hospitals CSV (account_id, hospital_name, city, state). Upserts by account_id."""
    text = await read_csv_upload(file)
    try:
        result = import_accounts_csv(db, text)
        db.commit()
    except CsvFormatError as e:
        db.rollback()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e)) from None
    return result
