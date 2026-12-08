import sqlite3

from fastapi import APIRouter, Depends, HTTPException, status

from ..ai.llm import ChatClient, LLMError, get_chat_client
from ..ai.summary import ClaimSummaryOut, summarize_claim
from ..database import get_db
from ..models import Claim
from ..security import get_current_user

router = APIRouter(prefix="/api/claims", tags=["ai"], dependencies=[Depends(get_current_user)])


def _summary(claim_id: int, refresh: bool, db: sqlite3.Connection, llm: ChatClient) -> ClaimSummaryOut:
    row = db.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Claim not found")
    try:
        return summarize_claim(db, Claim(**row), llm, refresh=refresh)
    except LLMError as e:
        raise HTTPException(e.status_code, e.message) from None


@router.get("/{claim_id}/ai-summary", response_model=ClaimSummaryOut)
def get_ai_summary(claim_id: int, db: sqlite3.Connection = Depends(get_db), llm: ChatClient = Depends(get_chat_client)):
    """AI summary of the claim. Served from cache unless the claim's data changed since it was written.
    Only de-identified data is sent to the model; `shared_with_ai` shows exactly what was sent."""
    return _summary(claim_id, False, db, llm)


@router.post("/{claim_id}/ai-summary", response_model=ClaimSummaryOut)
def regenerate_ai_summary(claim_id: int, db: sqlite3.Connection = Depends(get_db), llm: ChatClient = Depends(get_chat_client)):
    """Always asks the model for a fresh summary."""
    return _summary(claim_id, True, db, llm)
