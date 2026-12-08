"""AI-written narrative of the payments dashboard.

The model only ever sees aggregates of the current dashboard view:
  - hospitals (the payees) and payers are pseudonymised as "Hospital A", "Payer B", ... (lettered by amount);
  - no account ids, claim numbers, payment references, or individual payments;
  - no calendar dates: the period is described by its length and how long ago it ended;
  - amounts are rounded to whole dollars.
The real names are put back into the answer on our server.
"""

import hashlib
import json
import sqlite3
from datetime import date, datetime

from pydantic import BaseModel

from ..database import utcnow
from ..models import PaymentsNarrative
from ..payments.schemas import PaymentsSummary
from ..payments.service import PaymentFilters
from .deidentify import restore
from .llm import ChatClient
from .text import clean_output

PROMPT_VERSION = 2
MIN_PACE_DAYS = 7  # before this, month-to-date vs last month is noise
MAX_NARRATIVE_CHARS = 2500
EMPTY_NARRATIVE = "No payments were recovered in this view, so there is nothing to summarize. Try a wider time range or fewer filters."

SYSTEM_PROMPT = """You write the narrative for a revenue-cycle team's payments dashboard. The payments are money \
recovered from insurers (payers) on denied claims, paid to hospitals. Describe the dashboard in the JSON the user sends.

Rules:
- Use only facts in the JSON. Never guess or invent numbers, names, dates or causes.
- Hospitals and payers are pseudonymised as "Hospital A", "Payer B" and so on. Copy these labels exactly and never \
try to guess who they are.
- Quote dollar amounts and percentages exactly as given.
- "this_month_to_date" is a partial month; compare it with last month using daily_pace_vs_last_month, not raw totals. If that is \
"n/a", say it is too early in the month to compare and do not call it a decline.
- Write plain text with no markdown, bullets or headings, in two short paragraphs:
  1. The headline: total recovered and number of payments in the period, this month so far versus last month, and \
the trend across the over_time periods (rising, falling, steady, or uneven; name the strongest and weakest period).
  2. Where the money came from: the top hospitals and payers with their shares, and whether recoveries are \
concentrated in a few of them. Skip a breakdown that has only one entry because of a filter.
- Keep it under 150 words. Do not give advice."""


class PaymentsNarrativeOut(BaseModel):
    narrative: str
    model: str | None  # None when no model was needed (empty view)
    generated_at: datetime
    cached: bool
    shared_with_ai: dict[str, object] | None


def _usd(amount: float) -> str:
    n = round(amount)
    return f"-${-n:,}" if n < 0 else f"${n:,}"


def _pct(part: float, whole: float) -> str:
    return f"{round(100 * part / whole)}%" if whole else "0%"


def _letter(i: int) -> str:
    return chr(ord("A") + i) if i < 26 else str(i + 1)


def _ago(d: date, today: date) -> str:
    n = (today - d).days
    return "today" if n == 0 else (f"{n} day{'s' if n != 1 else ''} ago" if n > 0 else f"in {-n} days")


def build_narrative_input(
    s: PaymentsSummary, f: PaymentFilters, as_of: date
) -> tuple[dict[str, object], dict[str, str]]:
    restore_map: dict[str, str] = {}

    hospitals = []
    for i, h in enumerate(s.by_hospital):
        label = f"Hospital {_letter(i)}"
        restore_map[label] = h.hospital_name or f"account {h.account_id}"
        hospitals.append({"hospital": label, "total": _usd(h.total), "payments": h.count,
                          "share": _pct(h.total, s.range.total)})
    payers = []
    for i, p in enumerate(s.by_payer):
        if p.payer_name is None:
            label = "Unknown payer"
        else:
            label = f"Payer {_letter(i)}"
            restore_map[label] = p.payer_name
        payers.append({"payer": label, "total": _usd(p.total), "payments": p.count,
                       "share": _pct(p.total, s.range.total)})

    periods = []
    n = len(s.over_time)
    for i, b in enumerate(s.over_time):
        days = (b.end - b.start).days + 1
        name = f"{s.granularity} {i + 1} of {n}"
        if i == 0:
            name += " (oldest)"
        if i == n - 1:
            name += " (most recent)"
        periods.append({"period": name, "days": days, "total": _usd(b.total), "payments": b.count})

    tm, lm = s.this_month, s.last_month
    tm_days = (tm.end - tm.start).days + 1
    lm_days = (lm.end - lm.start).days + 1
    pace = None
    if tm_days < MIN_PACE_DAYS:
        pace = f"n/a (only {tm_days} day{'s' if tm_days != 1 else ''} into the month, too early to compare)"
    elif lm.total > 0:
        change = (tm.total / tm_days) / (lm.total / lm_days) - 1
        pace = f"{'+' if change >= 0 else ''}{round(100 * change)}%"

    payload: dict[str, object] = {
        "period": {
            "length_days": (s.end - s.start).days + 1 if s.start and s.end else "all recorded payments",
            "ends": _ago(s.end, as_of) if s.end else "most recent payment",
        },
        "filters": {
            "hospital": "one hospital only" if f.account_id else "all hospitals",
            "payer": "one payer only" if f.payer else "all payers",
        },
        "recovered": {
            "total": _usd(s.range.total),
            "payments": s.range.count,
            "average_payment": _usd(s.range.total / s.range.count) if s.range.count else "$0",
        },
        "this_month_to_date": {"total": _usd(tm.total), "payments": tm.count, "days_so_far": tm_days},
        "last_month": {"total": _usd(lm.total), "payments": lm.count, "days": lm_days},
        "daily_pace_vs_last_month": pace or "n/a (nothing recovered last month)",
        "over_time": periods,
        "by_hospital": hospitals,
        "by_payer": payers,
    }
    return payload, restore_map


def narrate_payments(
    db: sqlite3.Connection, s: PaymentsSummary, f: PaymentFilters, as_of: date, llm: ChatClient, *, refresh: bool = False
) -> PaymentsNarrativeOut:
    now = utcnow()
    if s.range.count == 0:
        return PaymentsNarrativeOut(narrative=EMPTY_NARRATIVE, model=None, generated_at=now, cached=False,
                                    shared_with_ai=None)

    payload, restore_map = build_narrative_input(s, f, as_of)
    key = json.dumps({"v": PROMPT_VERSION, "model": llm.model, "payload": payload, "names": restore_map},
                     sort_keys=True)
    input_hash = hashlib.sha256(key.encode()).hexdigest()

    row = db.execute("SELECT * FROM payments_narratives WHERE input_hash = ?", (input_hash,)).fetchone()
    cached = PaymentsNarrative(**row) if row else None
    if cached and not refresh:
        return PaymentsNarrativeOut(narrative=cached.narrative, model=cached.model,
                                    generated_at=cached.generated_at, cached=True, shared_with_ai=payload)

    raw = llm.complete(
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": "Dashboard data (JSON):\n" + json.dumps(payload, indent=2)},
        ]
    )
    narrative = restore(clean_output(raw, MAX_NARRATIVE_CHARS), restore_map)
    db.execute(
        """
        INSERT INTO payments_narratives (input_hash, model, narrative, generated_at)
        VALUES (:input_hash, :model, :narrative, :generated_at)
        ON CONFLICT (input_hash) DO UPDATE SET
            model = excluded.model, narrative = excluded.narrative, generated_at = excluded.generated_at
        """,
        {"input_hash": input_hash, "model": llm.model, "narrative": narrative, "generated_at": now},
    )
    db.commit()
    return PaymentsNarrativeOut(narrative=narrative, model=llm.model, generated_at=now, cached=False,
                                shared_with_ai=payload)
