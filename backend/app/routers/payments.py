import sqlite3
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from ..ai.llm import ChatClient, LLMError, get_chat_client
from ..ai.narrative import PaymentsNarrativeOut, narrate_payments
from ..database import get_db, utcnow
from ..claims.normalize import normalize_account_id, normalize_claim_number
from ..claims.schemas import ClaimStatus, PaymentOut
from ..claims.service import paid_cents, payment_out, to_cents
from ..payments.schemas import PaymentFilterOptions, PaymentIn, PaymentRow, PaymentsSummary
from ..payments.service import (
    PaymentFilters,
    filter_options,
    normalize_reference,
    query_payments,
    summarize,
    upsert_payment,
)
from ..security import get_current_user
from ..validation import json_body_docs, valid_payment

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
def list_payments(f: PaymentFilters = Depends(payment_filters), db: sqlite3.Connection = Depends(get_db)):
    """Payments matching the filters, most recent first."""
    return query_payments(db, f)


@router.get("/summary", response_model=PaymentsSummary)
def payments_summary(
    f: PaymentFilters = Depends(payment_filters),
    as_of: date | None = Query(None, description="'Today' for this-month figures; defaults to the server date"),
    db: sqlite3.Connection = Depends(get_db),
):
    """Money recovered: totals for the range, this month, over time, by hospital and by payer."""
    return summarize(db, f, as_of or date.today())


def _narrative(f: PaymentFilters, as_of: date | None, refresh: bool, db: sqlite3.Connection, llm: ChatClient):
    today = as_of or date.today()
    try:
        return narrate_payments(db, summarize(db, f, today), f, today, llm, refresh=refresh)
    except LLMError as e:
        raise HTTPException(e.status_code, e.message) from None


@router.get("/ai-narrative", response_model=PaymentsNarrativeOut)
def payments_ai_narrative(
    f: PaymentFilters = Depends(payment_filters),
    as_of: date | None = Query(None),
    db: sqlite3.Connection = Depends(get_db),
    llm: ChatClient = Depends(get_chat_client),
):
    """AI-written narrative of the dashboard for these filters (cached). The model sees only pseudonymised
    aggregates; `shared_with_ai` shows exactly what was sent."""
    return _narrative(f, as_of, False, db, llm)


@router.post("/ai-narrative", response_model=PaymentsNarrativeOut)
def regenerate_payments_ai_narrative(
    f: PaymentFilters = Depends(payment_filters),
    as_of: date | None = Query(None),
    db: sqlite3.Connection = Depends(get_db),
    llm: ChatClient = Depends(get_chat_client),
):
    """Always asks the model for a fresh narrative."""
    return _narrative(f, as_of, True, db, llm)


@router.get("/filter-options", response_model=PaymentFilterOptions)
def payments_filter_options(db: sqlite3.Connection = Depends(get_db)):
    return filter_options(db)



@router.put("/{reference}", response_model=PaymentOut, openapi_extra=json_body_docs(PaymentIn))
def put_payment(
    reference: str,
    response: Response,
    data: PaymentIn = Depends(valid_payment),
    db: sqlite3.Connection = Depends(get_db),
):
    """Record one payment, identified by the payer's reference. 201 if created, 200 if updated or unchanged.
    400 if the body breaks a validation rule (see app/validation.py). The payment must be for a claim that
    is already in the system.

    409 if the claim is already Paid: it takes no further payments of any kind. When this payment brings the claim's total
    received up to its expected amount (outstanding <= 0), the claim's status becomes Paid."""
    ref = normalize_reference(reference)
    if not ref:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "reference is required")
    acct, number = normalize_account_id(data.account_id), normalize_claim_number(data.claim_number)
    claim = db.execute(
        "SELECT id, status, expected_amount_cents FROM claims WHERE account_id = ? AND claim_number = ?",
        (acct, number),
    ).fetchone()
    if claim is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"No claim {acct}/{number} exists; import the claim first")
    amount_cents = to_cents(data.amount)

    if claim["status"] == ClaimStatus.PAID.value:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Claim {acct}/{number} is already Paid and takes no further payments; "
            "change its status first if this payment is genuine",
        )

    payment, outcome = upsert_payment(db, ref, claim["id"], data.payment_date, amount_cents)
    if claim["status"] != ClaimStatus.PAID.value and paid_cents(db, claim["id"]) >= claim["expected_amount_cents"]:
        db.execute(
            "UPDATE claims SET status = ?, updated_at = ? WHERE id = ?",
            (ClaimStatus.PAID.value, utcnow(), claim["id"]),
        )
    db.commit()
    response.status_code = status.HTTP_201_CREATED if outcome == "created" else status.HTTP_200_OK
    return payment_out(payment)
