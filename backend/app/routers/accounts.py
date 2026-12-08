import sqlite3

from fastapi import APIRouter, Depends

from ..database import get_db
from ..payments.schemas import AccountOut
from ..security import get_current_user

router = APIRouter(prefix="/api/accounts", tags=["accounts"], dependencies=[Depends(get_current_user)])


@router.get("", response_model=list[AccountOut])
def list_accounts(db: sqlite3.Connection = Depends(get_db)):
    rows = db.execute("SELECT account_id, hospital_name, city, state FROM accounts ORDER BY account_id")
    return [AccountOut(**row) for row in rows]
