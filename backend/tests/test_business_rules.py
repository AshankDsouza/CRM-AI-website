"""Business rules from the challenge brief, each tested end to end through the API where possible.

The rules (Instructions.md, "The business"):
  - A claim is paid when the payer's money arrives, not when someone says it will. Reps are often wrong.
  - An appeal has to be filed within 180 days of the day we receive the denial letter.
  - Sign in, so we always know who did what.
  - Hospitals send us their claims again and again (each resend must update the claim, not lose its history).
"""

from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.ai.deidentify import appeal_deadline
from app.ai.llm import get_chat_client
from app.main import app
from app.models import Claim
from tests.test_ai_summary import FakeLLM

HEADER = (
    "account_id,claim_number,patient_ref,payer_name,date_of_service,billed_amount,expected_amount,"
    "denial_date,denial_received_date,denial_reason,status,next_follow_up,created_at\n"
)
ROW = "H01,1234567,PT-1,Acme Health,2026-07-01,100.00,50.00,2026-08-01,2026-08-05,Coding mismatch,New,,2026-08-06T10:00\n"
PAYMENTS_HEADER = "account_id,claim_number,payment_date,amount,reference\n"


def upload_claims(client: TestClient, text: str) -> dict:
    r = client.put("/api/claims/import", files={"file": ("claims.csv", text.encode(), "text/csv")})
    assert r.status_code == 200, r.text
    return r.json()


def only_claim(client: TestClient) -> dict:
    claims = client.get("/api/claims").json()
    assert len(claims) == 1
    return claims[0]


@pytest.fixture
def fake_llm():
    fake = FakeLLM()
    app.dependency_overrides[get_chat_client] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_chat_client, None)


def test_claim_counts_as_paid_only_when_money_arrives(auth_client, load_csv, fake_llm):
    """A rep promising payment (or even saying it's paid) changes nothing; a recorded payment does."""
    upload_claims(auth_client, HEADER + ROW)
    claim_id = only_claim(auth_client)["id"]
    auth_client.post(f"/api/claims/{claim_id}/activities", json={
        "type": "Call",
        "note": "Rep said the claim was paid in full and they will send $50.00 within two weeks.",
    })

    def money() -> tuple[str, str, float]:
        claim = auth_client.post(f"/api/claims/{claim_id}/ai-summary").json()["shared_with_ai"]["claim"]
        recovered = auth_client.get("/api/payments/summary", params={"as_of": "2026-12-01"}).json()["range"]["total"]
        return claim["paid"], claim["outstanding"], recovered

    assert money() == ("$0", "$50", 0)  # the rep's word is not money

    load_csv("payments", PAYMENTS_HEADER + "H01,1234567,2026-11-20,30.00,PMT-1\n")
    assert money() == ("$30", "$20", 30.0)  # partial payment: the rest is still owed
    assert auth_client.get(f"/api/claims/{claim_id}/payments").json()[0]["amount"] == 30.0


@pytest.mark.parametrize(
    ("received_days_ago", "days_left", "urgent", "closed"),
    [
        (150, 30, False, False),  # a month left: not yet urgent
        (151, 29, True, False),   # under 30 days: urgent
        (180, 0, True, False),    # the last day: still open
        (181, -1, True, True),    # one day late: the money is gone
    ],
)
def test_appeal_window_is_180_days_from_receiving_the_denial_letter(received_days_ago, days_left, urgent, closed):
    today = date(2026, 12, 6)
    received = today - timedelta(days=received_days_ago)
    # The payer dated the denial 20 days before we received it: the window starts at receipt, not the denial date.
    claim = Claim(status="New", denial_date=received - timedelta(days=20), denial_received_date=received)

    deadline = appeal_deadline(claim, today)

    assert deadline == {
        "counted_from": "denial letter received",
        "days_left": days_left,
        "urgent": urgent,
        "window_closed": closed,
    }


def test_appeal_window_edge_cases():
    today = date(2026, 12, 6)
    # Received date missing (e.g. a 01/01/1900 placeholder was cleaned to empty): fall back to the denial date, and say so.
    fallback = appeal_deadline(Claim(status="In Review", denial_date=today - timedelta(days=100)), today)
    assert isinstance(fallback, dict)
    assert (fallback["days_left"], fallback["counted_from"]) == (80, "denial date (received date missing)")
    # Once appealed, paid or finally denied, there is no appeal deadline to chase.
    for status in ("Appealed", "Paid", "Denied - Final"):
        claim = Claim(status=status, denial_received_date=today - timedelta(days=170))
        assert appeal_deadline(claim, today) == f"not applicable (status is {status})"


def test_work_log_always_records_the_signed_in_analyst(auth_client):
    """Who did what comes from the login token, never from the request body, and survives corrections."""
    upload_claims(auth_client, HEADER + ROW)
    claim_id = only_claim(auth_client)["id"]

    r = auth_client.post(f"/api/claims/{claim_id}/activities", json={
        "type": "Call", "note": "Left voicemail", "author": "Someone Else",  # attempt to log as someone else
    })
    assert r.status_code == 201
    logged = r.json()
    assert logged["author"] == "T"  # the signed-in analyst (see conftest.auth_client)

    other = TestClient(app)
    token = other.post("/api/auth/signup", json={
        "email": "o@example.com", "full_name": "Other Analyst", "password": "password123",
    }).json()["access_token"]
    other.headers["Authorization"] = f"Bearer {token}"
    assert other.patch(f"/api/activities/{logged['id']}", json={"note": "Rewritten"}).status_code == 403

    fixed = auth_client.patch(f"/api/activities/{logged['id']}", json={"note": "Left voicemail with provider line"}).json()
    assert fixed["author"] == "T"
    assert fixed["created_at"] == logged["created_at"]  # original entry time is kept
    assert fixed["edited_at"] is not None  # and the correction is visible


def test_resent_claim_updates_in_place_without_losing_its_history(auth_client, load_csv):
    """Hospitals resend claims: the newer version replaces the claim's details, but payments and logged
    work stay attached to the same claim instead of creating a duplicate."""
    upload_claims(auth_client, HEADER + ROW)
    original = only_claim(auth_client)
    auth_client.post(f"/api/claims/{original['id']}/activities", json={"type": "Note", "note": "Appeal drafted"})
    load_csv("payments", PAYMENTS_HEADER + "H01,1234567,2026-11-20,10.00,PMT-1\n")

    # Resent a month later with a corrected expected amount; the claim number is zero-padded this time.
    resent = (ROW.replace("H01,1234567", "H01,  0001234567")
                 .replace(",50.00,", ",75.00,")
                 .replace("2026-08-06T10:00", "2026-09-06T10:00"))
    result = upload_claims(auth_client, HEADER + resent)

    assert (result["created"], result["updated"]) == (0, 1)
    claim = only_claim(auth_client)
    assert claim["id"] == original["id"]
    assert claim["expected_amount"] == 75.0
    assert datetime.fromisoformat(claim["created_at"]) == datetime(2026, 9, 6, 10, 0)
    assert [p["amount"] for p in auth_client.get(f"/api/claims/{claim['id']}/payments").json()] == [10.0]
    assert [a["note"] for a in auth_client.get(f"/api/claims/{claim['id']}/activities").json()] == ["Appeal drafted"]
