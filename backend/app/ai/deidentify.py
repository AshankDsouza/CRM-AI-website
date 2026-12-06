"""Turn a claim into data that can be sent to an AI model without identifying the claim or patient.

What is sent:
  - status, denial reason, amounts (rounded to whole dollars), and how many days ago things
    happened; no calendar dates;
  - the payer as the placeholder [PAYER] and analysts as "Analyst 1", "Analyst 2", ...;
  - activity notes, after scrubbing (see Scrubber).

What is never sent: account id, hospital, claim number, patient ref, payment references,
analyst names, calendar dates.

Placeholders are swapped back into the model's answer on our server (see `restore`), so the
analyst still reads "Called Pioneer Mutual Health" while the model only ever saw "[PAYER]".

Scrubbing free text with rules is best-effort: it removes every identifier pattern we know about
(ids, dates, phone numbers, emails, URLs, known payer/hospital/analyst names, names after words like
"rep" or "Dr."), but cannot recognise every possible person's name in arbitrary prose.
"""

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import date

from ..claims.schemas import ClaimStatus
from ..models import Activity, Claim, Payment

APPEAL_WINDOW_DAYS = 180
URGENT_DAYS = 30
MAX_ACTIVITIES = 25
MAX_NOTE_CHARS = 500

PAYER = "[PAYER]"
OTHER_PAYER = "[OTHER PAYER]"
HOSPITAL = "[HOSPITAL]"
OTHER_HOSPITAL = "[OTHER HOSPITAL]"
NAME = "[NAME]"
ID = "[ID]"
DATE = "[DATE]"
PHONE = "[PHONE]"
EMAIL = "[EMAIL]"
URL = "[URL]"

_MONTH = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|"
    r"Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
)
_RE_MONEY = re.compile(r"\$\s?\d[\d,]*(?:\.\d+)?")
_RE_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_RE_URL = re.compile(r"\b(?:https?://|www\.)\S+", re.IGNORECASE)
_RE_SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_RE_PHONE = re.compile(r"(?:\+?1[\s.-]?)?(?:\(\d{3}\)|\b\d{3})[\s.-]?\d{3}[\s.-]?\d{4}\b")
_RE_DATES = [
    re.compile(r"\b\d{1,4}[/.-]\d{1,2}[/.-]\d{1,4}\b"),
    re.compile(rf"\b{_MONTH}\.?\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,?\s+\d{{4}})?\b", re.IGNORECASE),
    re.compile(rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+(?:of\s+)?{_MONTH}\b\.?(?:,?\s+\d{{4}})?", re.IGNORECASE),
    re.compile(rf"\b{_MONTH}\s+\d{{4}}\b", re.IGNORECASE),
]
_RE_HONORIFIC_NAME = re.compile(r"\b(?:Mr|Mrs|Ms|Miss|Mx|Dr)\.?\s+[A-Z][A-Za-z'-]+(?:\s+[A-Z][A-Za-z'-]+)?")
# A capitalised name right after a word that usually introduces a person ("rep (Dana)", "spoke with John Smith").
_RE_CONTEXT_NAME = re.compile(
    r"\b((?i:rep|representative|agent|supervisor|manager|spoke\s+(?:with|to)|talked\s+(?:with|to)|"
    r"per|ask(?:ed)?\s+for|contact|named?|patient|pt|member|subscriber|caller|guarantor))"
    r"(\s*[:(,-]\s*|\s+)"
    r"([A-Z][a-z'-]+(?:\s+[A-Z]\.)?(?:\s+[A-Z][a-z'-]+)?)(\)?)"
)
# Tokens that contain digits: anything id-like is removed; plain small numbers stay.
_RE_TOKEN = re.compile(r"[A-Za-z0-9#][A-Za-z0-9#_/.-]*[A-Za-z0-9]|\d")
_RE_HARMLESS_TOKEN = re.compile(
    r"^(?:\d+(?:st|nd|rd|th|am|pm|k|x|hrs?|mins?)|\d+-(?:day|days|week|weeks|month|months|year|years|"
    r"hour|hours|business|calendar)|ICD-?(?:9|10)(?:-CM|-PCS)?|UB-?04|CMS-?1500)$",
    re.IGNORECASE,
)
_RE_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def _name_pattern(name: str) -> re.Pattern[str]:
    """Case-insensitive, whitespace-tolerant whole-phrase match."""
    words = [re.escape(w) for w in name.split()]
    return re.compile(r"(?<![\w])" + r"\s+".join(words) + r"(?![\w])", re.IGNORECASE)


@dataclass
class Scrubber:
    """Removes identifying details from free text. Replacements are made through sentinels so later
    rules never re-match an inserted placeholder."""

    payer: str | None
    other_payers: Iterable[str] = ()
    hospital: str | None = None
    other_hospitals: Iterable[str] = ()
    claim_identifiers: Iterable[str] = ()
    analysts: dict[str, str] = field(default_factory=dict)  # real name -> "Analyst N"

    def __post_init__(self) -> None:
        phrases: list[tuple[str, str]] = []
        for value in self.claim_identifiers:
            if value:
                phrases.append((value, ID))
        for real, label in self.analysts.items():
            phrases.append((real, label))
        if self.payer:
            phrases.append((self.payer, PAYER))
        phrases += [(p, OTHER_PAYER) for p in self.other_payers if p and p != self.payer]
        if self.hospital:
            phrases.append((self.hospital, HOSPITAL))
        phrases += [(h, OTHER_HOSPITAL) for h in self.other_hospitals if h and h != self.hospital]
        # Longest first so "Summit Benefits Group West" wins over "Summit Benefits Group".
        phrases.sort(key=lambda p: len(p[0]), reverse=True)
        self._phrases = [(_name_pattern(text), label) for text, label in phrases if text.strip()]
        # Claim numbers are stored without leading zeros; notes may still write "0007738390".
        self._phrases[:0] = [
            (re.compile(rf"(?<!\w)0*{re.escape(v)}(?!\w)"), ID) for v in self.claim_identifiers if v and v.isdigit()
        ]

    def scrub(self, text: str) -> str:
        held: list[str] = []

        def hold(value: str) -> str:
            held.append(value)
            return f"\x00{len(held) - 1}\x00"

        def sub(pattern: re.Pattern[str], repl: str | Callable[[re.Match[str]], str]) -> None:
            nonlocal text
            text = pattern.sub(repl if callable(repl) else (lambda _m: hold(repl)), text)

        text = _RE_CONTROL.sub(" ", text)
        sub(_RE_MONEY, lambda m: hold(m.group(0)))  # amounts are kept as-is
        sub(_RE_EMAIL, EMAIL)
        sub(_RE_URL, URL)
        for pattern, label in self._phrases:
            sub(pattern, label)
        sub(_RE_SSN, ID)
        for pattern in _RE_DATES:
            sub(pattern, DATE)
        sub(_RE_PHONE, PHONE)
        sub(_RE_HONORIFIC_NAME, NAME)
        sub(_RE_CONTEXT_NAME, lambda m: m.group(1) + m.group(2) + hold(NAME) + m.group(4))
        sub(_RE_TOKEN, lambda m: hold(ID) if _is_identifier(m.group(0)) else m.group(0))

        text = re.sub(r"\x00(\d+)\x00", lambda m: held[int(m.group(1))], text)
        text = " ".join(text.split())
        return text if len(text) <= MAX_NOTE_CHARS else text[: MAX_NOTE_CHARS - 1].rstrip() + "…"


def _is_identifier(token: str) -> bool:
    digits = sum(c.isdigit() for c in token)
    if digits == 0 or _RE_HARMLESS_TOKEN.match(token):
        return False
    letters = sum(c.isalpha() for c in token)
    if letters == 0:
        return digits >= 5  # long numbers (claim, member, phone fragments); keeps "2", "30-45", "2026"
    return digits >= 2  # mixed letters + digits: PT-60829, MBR-123456, CALL-55102, H04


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
    activities: list[Activity],
    *,
    hospital: str | None,
    known_payers: Iterable[str],
    known_hospitals: Iterable[str],
    today: date,
) -> SummaryInput:
    recent = sorted(activities, key=lambda a: (a.activity_date, a.id))[-MAX_ACTIVITIES:]

    analysts: dict[str, str] = {}
    for a in recent:
        if a.author and a.author not in analysts:
            analysts[a.author] = f"Analyst {len(analysts) + 1}"

    scrubber = Scrubber(
        payer=claim.payer_name,
        other_payers=known_payers,
        hospital=hospital,
        other_hospitals=known_hospitals,
        claim_identifiers=[claim.claim_number, claim.patient_ref, claim.account_id]
        + [p.reference for p in payments],
        analysts=analysts,
    )

    paid_cents = sum(p.amount_cents for p in payments)
    claim_part: dict[str, object] = {
        "status": claim.status,
        "payer": PAYER if claim.payer_name else None,
        "denial_reason": scrubber.scrub(claim.denial_reason) if claim.denial_reason else None,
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
        "activities": [
            {
                "when": _ago(a.activity_date, today),
                "type": a.type,
                "by": analysts.get(a.author, "Analyst"),
                "note": scrubber.scrub(a.note),
            }
            for a in recent
        ],
    }
    if len(activities) > len(recent):
        payload["older_activities_omitted"] = len(activities) - len(recent)

    restore_map: dict[str, str] = {label: real for real, label in analysts.items()}
    if claim.payer_name:
        restore_map[PAYER] = claim.payer_name
    if hospital:
        restore_map[HOSPITAL] = hospital
    return SummaryInput(payload=payload, restore_map=restore_map)


def restore(text: str, restore_map: dict[str, str]) -> str:
    """Put the real payer / hospital / analyst names back into the model's answer (server-side only)."""
    if not restore_map:
        return text
    keys = sorted(restore_map, key=len, reverse=True)
    pattern = re.compile("|".join(re.escape(k) + (r"\b" if k[-1].isalnum() else "") for k in keys))
    return pattern.sub(lambda m: restore_map[m.group(0)], text)
