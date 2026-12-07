from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Account
from ..payments.schemas import AccountOut
from ..security import get_current_user

router = APIRouter(prefix="/api/accounts", tags=["accounts"], dependencies=[Depends(get_current_user)])


@router.get("", response_model=list[AccountOut])
def list_accounts(db: Session = Depends(get_db)):
    return [AccountOut(account_id=a.account_id, hospital_name=a.hospital_name, city=a.city, state=a.state)
            for a in db.scalars(select(Account).order_by(Account.account_id))]

