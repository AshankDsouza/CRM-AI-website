from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from ..claims.normalize import CsvFormatError
from ..claims.related_import import import_payments_csv
from ..claims.schemas import ImportResult
from ..database import get_db
from ..security import get_current_user
from ..uploads import read_csv_upload

router = APIRouter(prefix="/api/payments", tags=["payments"], dependencies=[Depends(get_current_user)])


@router.put("/import", response_model=ImportResult)
async def import_payments(file: UploadFile, db: Session = Depends(get_db)):
    """Upload payments CSV. Payments are identified by `reference`: new ones are created, existing ones updated."""
    text = await read_csv_upload(file)
    try:
        result = import_payments_csv(db, text)
        db.commit()
    except CsvFormatError as e:
        db.rollback()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e)) from None
    return result
