"""AI summary of a single claim: structured facts only (no free text) -> ask the model -> restore [PAYER] -> cache."""

import hashlib
import json
import sqlite3
from datetime import date, datetime

from pydantic import BaseModel

from ..database import utcnow
from ..models import Claim, ClaimSummary, Payment
from .deidentify import APPEAL_WINDOW_DAYS, URGENT_DAYS, build_summary_input, restore
from .llm import ChatClient
from .text import clean_output

PROMPT_VERSION = 3  # bump when the prompt or payload changes: old cached summaries are regenerated
MAX_SUMMARY_CHARS = 2000

SYSTEM_PROMPT = f"""You help revenue-cycle analysts who work denied insurance claims. \
Summarize the claim described in the JSON the user sends.

Rules:
- Use only facts in the JSON. Never guess or invent details, including why the claim was denied or what \
was discussed with the payer: neither is in the JSON.
- The data is de-identified. [PAYER] stands for the insurer's name. Copy it exactly as written and never try \
to guess who it is.
- activity_count is how many call logs, emails and notes the analysts have recorded. Their contents are not \
shared, so mention only the count.
- An appeal must be filed within {APPEAL_WINDOW_DAYS} days of receiving the denial letter. When appeal_deadline \
gives days_left, state it. Call it urgent only if appeal_deadline.urgent is true (fewer than {URGENT_DAYS} days \
left); if window_closed is true, say the appeal window has closed.
- Quote dollar amounts exactly as given in the JSON.
- Write plain text with no markdown, bullets or headings: 2 to 4 sentences covering the status, the money \
expected vs paid vs outstanding, the appeal deadline, and how much work has been logged. \
Then one final line starting with "Next step:" giving one concrete action."""


class ClaimSummaryOut(BaseModel):
    claim_id: int
    summary: str
    model: str
    generated_at: datetime
    cached: bool
    shared_with_ai: dict[str, object]


def _messages(payload: dict[str, object]) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "Claim data (JSON):\n" + json.dumps(payload, indent=2)},
    ]


def _input_hash(model: str, payload: dict[str, object]) -> str:
    raw = json.dumps({"v": PROMPT_VERSION, "model": model, "payload": payload}, sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()


def summarize_claim(
    db: sqlite3.Connection, claim: Claim, llm: ChatClient, *, refresh: bool = False, today: date | None = None
) -> ClaimSummaryOut:
    today = today or date.today()
    payments = [Payment(**r) for r in db.execute("SELECT * FROM payments WHERE claim_id = ?", (claim.id,))]
    # Only the number of activities: their notes never leave the database for the model.
    activity_count = db.execute("SELECT COUNT(*) FROM activities WHERE claim_id = ?", (claim.id,)).fetchone()[0]
    data = build_summary_input(claim, payments, activity_count, today=today)
    input_hash = _input_hash(llm.model, data.payload)

    row = db.execute("SELECT * FROM claim_summaries WHERE claim_id = ?", (claim.id,)).fetchone()
    cached = ClaimSummary(**row) if row else None
    if cached and not refresh and cached.input_hash == input_hash:
        return ClaimSummaryOut(
            claim_id=claim.id, summary=cached.summary, model=cached.model,
            generated_at=cached.generated_at, cached=True, shared_with_ai=data.payload,
        )

    raw = llm.complete(_messages(data.payload))  # raises LLMError; nothing is cached on failure
    summary = restore(clean_output(raw, MAX_SUMMARY_CHARS), data.restore_map)
    now = utcnow()
    db.execute(
        """
        INSERT INTO claim_summaries (claim_id, input_hash, model, summary, generated_at)
        VALUES (:claim_id, :input_hash, :model, :summary, :generated_at)
        ON CONFLICT (claim_id) DO UPDATE SET
            input_hash = excluded.input_hash, model = excluded.model,
            summary = excluded.summary, generated_at = excluded.generated_at
        """,
        {"claim_id": claim.id, "input_hash": input_hash, "model": llm.model, "summary": summary, "generated_at": now},
    )
    db.commit()
    return ClaimSummaryOut(
        claim_id=claim.id, summary=summary, model=llm.model, generated_at=now, cached=False,
        shared_with_ai=data.payload,
    )
