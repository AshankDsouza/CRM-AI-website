from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from ..ai.llm import ChatClient, LLMError, get_chat_client
from ..ai.narrative import PaymentsNarrativeOut, narrate_payments
from ..claims.normalize import CsvFormatError
from ..claims.related_import import import_payments_csv
from ..claims.schemas import ImportResult
from ..database import get_db
from ..payments.schemas import PaymentFilterOptions, PaymentRow, PaymentsSummary
from ..payments.service import PaymentFilters, filter_options, query_payments, summarize
from ..security import get_current_user
from ..uploads import read_csv_upload

router = APIRouter(prefix="/api/payments", tags=["payments"], dependencies=[Depends(get_current_user)])


def payment_filters(
    start: date | None = Query(None, description="Inclusive, YYYY-MM-DD"),
    end: date | None = Query(None, description="Inclusive, YYYY-MM-DD"),
    account_id: str | None = Query(None, description="Hospital account, e.g. H03"),
    payer: str | None = Query(None, description="Exact payer name"),
) -> PaymentFilters:
    if start and end and start > end:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "start must be on or before end")
    return PaymentFilters(
        start=start, end=end,
        account_id=account_id.strip().upper() if account_id and account_id.strip() else None,
        payer=payer.strip() if payer and payer.strip() else None,
    )


@router.get("", response_model=list[PaymentRow])
def list_payments(f: PaymentFilters = Depends(payment_filters), db: Session = Depends(get_db)):
    """Payments matching the filters, most recent first."""
    return query_payments(db, f)


@router.get("/summary", response_model=PaymentsSummary)
def payments_summary(
    f: PaymentFilters = Depends(payment_filters),
    as_of: date | None = Query(None, description="'Today' for this-month figures; defaults to the server date"),
    db: Session = Depends(get_db),
):
    """Money recovered: totals for the range, this month, over time, by hospital and by payer."""
    return summarize(db, f, as_of or date.today())


def _narrative(f: PaymentFilters, as_of: date | None, refresh: bool, db: Session, llm: ChatClient):
    today = as_of or date.today()
    try:
        return narrate_payments(db, summarize(db, f, today), f, today, llm, refresh=refresh)
    except LLMError as e:
        raise HTTPException(e.status_code, e.message) from None


@router.get("/ai-narrative", response_model=PaymentsNarrativeOut)
def payments_ai_narrative(
    f: PaymentFilters = Depends(payment_filters),
    as_of: date | None = Query(None),
    db: Session = Depends(get_db),
    llm: ChatClient = Depends(get_chat_client),
):
    """AI-written narrative of the dashboard for these filters (cached). The model sees only pseudonymised
    aggregates; `shared_with_ai` shows exactly what was sent."""
    return _narrative(f, as_of, False, db, llm)


@router.post("/ai-narrative", response_model=PaymentsNarrativeOut)
def regenerate_payments_ai_narrative(
    f: PaymentFilters = Depends(payment_filters),
    as_of: date | None = Query(None),
    db: Session = Depends(get_db),
    llm: ChatClient = Depends(get_chat_client),
):
    """Always asks the model for a fresh narrative."""
    return _narrative(f, as_of, True, db, llm)


@router.get("/filter-options", response_model=PaymentFilterOptions)
def payments_filter_options(db: Session = Depends(get_db)):
    return filter_options(db)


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
