"""Turn a claim into data that can be sent to an AI model without identifying the claim or patient.

What is sent: structured fields only.
  - status, amounts (rounded to whole dollars), how many days ago things happened (no calendar dates),
    the appeal deadline, each payment's amount and age;
  - the payer as the placeholder [PAYER];
  - how many activities (call logs, emails, notes) have been logged: a count, nothing else.

What is never sent: any free text. Activity notes and the denial reason are typed by people or copied from
hospital files, so they could carry identifying details or instructions aimed at the model (prompt injection);
leaving them out removes both risks entirely. Also never sent: account id, hospital, claim number, patient ref,
payment references, analyst names, calendar dates.

The placeholder is swapped back into the model's answer on our server (see `restore`), so the analyst still
reads "Pioneer Mutual Health" while the model only ever saw "[PAYER]".
"""

import re
from dataclasses import dataclass
from datetime import date

from ..claims.schemas import ClaimStatus
from ..models import Claim, Payment

APPEAL_WINDOW_DAYS = 180
URGENT_DAYS = 30

PAYER = "[PAYER]"


# --- building the payload --------------------------------------------------------------

def _ago(d: date, today: date) -> str:
    n = (today - d).days
    if n == 0:
        return "today"
    if n < 0:
        return f"in {-n} day{'s' if n != -1 else ''}"
    return f"{n} day{'s' if n != 1 else ''} ago"


def _dollars(cents: int) -> str:
    """Whole dollars, pre-formatted ("$23,697") so small models quote it instead of inventing a format."""
    n = round(cents / 100)
    return f"-${-n:,}" if n < 0 else f"${n:,}"


def appeal_deadline(claim: Claim, today: date) -> dict[str, object] | str:
    """The appeal must be filed within 180 days of receiving the denial letter."""
    if claim.status not in (ClaimStatus.NEW.value, ClaimStatus.IN_REVIEW.value):
        return f"not applicable (status is {claim.status})"
    anchor = claim.denial_received_date or claim.denial_date
    if anchor is None:
        return "unknown (no denial date on file)"
    days_left = APPEAL_WINDOW_DAYS - (today - anchor).days
    return {
        "counted_from": "denial letter received" if claim.denial_received_date else "denial date (received date missing)",
        "days_left": days_left,
        "window_closed": days_left < 0,
        "urgent": days_left < URGENT_DAYS,
    }


@dataclass
class SummaryInput:
    payload: dict[str, object]
    restore_map: dict[str, str]


def build_summary_input(
    claim: Claim,
    payments: list[Payment],
    activity_count: int,
    *,
    today: date,
) -> SummaryInput:
    """Structured facts only: no denial reason and no activity notes, authors, types or dates (see module doc)."""
    paid_cents = sum(p.amount_cents for p in payments)
    claim_part: dict[str, object] = {
        "status": claim.status,
        "payer": PAYER if claim.payer_name else None,
        "billed": _dollars(claim.billed_amount_cents),
        "expected": _dollars(claim.expected_amount_cents),
        "paid": _dollars(paid_cents),
        "outstanding": _dollars(claim.expected_amount_cents - paid_cents),
        "service_was": _ago(claim.date_of_service, today),
        "denied": _ago(claim.denial_date, today) if claim.denial_date else None,
        "denial_letter_received": _ago(claim.denial_received_date, today) if claim.denial_received_date else None,
        "appeal_deadline": appeal_deadline(claim, today),
        "next_follow_up": _ago(claim.next_follow_up, today) if claim.next_follow_up else None,
    }
    payload: dict[str, object] = {
        "claim": claim_part,
        "payments": [
            {"when": _ago(p.payment_date, today), "amount": _dollars(p.amount_cents)}
            for p in sorted(payments, key=lambda p: (p.payment_date, p.id))
        ],
        "activity_count": activity_count,
    }
    restore_map = {PAYER: claim.payer_name} if claim.payer_name else {}
    return SummaryInput(payload=payload, restore_map=restore_map)


def restore(text: str, restore_map: dict[str, str]) -> str:
    """Put the real names back into the model's answer (server-side only)."""
    if not restore_map:
        return text
    keys = sorted(restore_map, key=len, reverse=True)
    pattern = re.compile("|".join(re.escape(k) + (r"\b" if k[-1].isalnum() else "") for k in keys))
    return pattern.sub(lambda m: restore_map[m.group(0)], text)
