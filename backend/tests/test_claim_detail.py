from datetime import date, timedelta
from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parents[2] / "data"


def upload(client, path: str, text: str):
    return client.put(path, files={"file": ("f.csv", text.encode(), "text/csv")})


@pytest.fixture
def loaded(auth_client):
    upload(auth_client, "/api/claims/import", (DATA / "claims.csv").read_text())
    return auth_client


def claim_id(client, account_id: str, claim_number: str) -> int:
    for c in client.get("/api/claims").json():
        if (c["account_id"], c["claim_number"]) == (account_id, claim_number):
            return c["id"]
    raise AssertionError(f"{account_id}/{claim_number} not found")


# --- detail + status ----------------------------------------------------------------------

def test_get_claim_and_404(loaded):
    cid = claim_id(loaded, "H03", "8148451")
    assert loaded.get(f"/api/claims/{cid}").json()["claim_number"] == "8148451"
    assert loaded.get("/api/claims/99999").status_code == 404


def test_update_status(loaded):
    cid = claim_id(loaded, "H08", "6362939")
    r = loaded.patch(f"/api/claims/{cid}/status", json={"status": "appealed"})
    assert r.status_code == 200 and r.json()["status"] == "Appealed"
    assert loaded.get(f"/api/claims/{cid}").json()["status"] == "Appealed"
    assert loaded.patch(f"/api/claims/{cid}/status", json={"status": "Lost"}).status_code == 422



# --- status rules: no hand-set Paid, Denied - Final only reopens to New (with a reason) ------------

CLAIMS_HEADER = (
    "account_id,claim_number,patient_ref,payer_name,date_of_service,billed_amount,expected_amount,"
    "denial_date,denial_received_date,denial_reason,status,next_follow_up,created_at\n"
)


def one_claim(client, status: str) -> int:
    """Upload a single claim with this status and return its id."""
    row = f"H01,1234567,PT-1,Acme Health,2026-07-01,100.00,50.00,2026-08-01,2026-08-05,Coding mismatch,{status},2026-12-01,\n"
    assert upload(client, "/api/claims/import", CLAIMS_HEADER + row).status_code == 200
    return claim_id(client, "H01", "1234567")


def set_status(client, cid: int, status: str, reopen_reason: str | None = None):
    body = {"status": status} if reopen_reason is None else {"status": status, "reopen_reason": reopen_reason}
    return client.patch(f"/api/claims/{cid}/status", json=body)


@pytest.mark.parametrize("current", ["New", "In Review", "Appealed", "Denied - Final", "Paid"])
def test_status_cannot_be_set_to_paid_by_hand(auth_client, current):
    cid = one_claim(auth_client, current)
    r = set_status(auth_client, cid, "Paid")
    assert r.status_code == 400, r.text
    assert "cannot be set to Paid" in r.json()["detail"]
    assert auth_client.get(f"/api/claims/{cid}").json()["status"] == current


@pytest.mark.parametrize("wanted", ["In Review", "Appealed"])
def test_denied_claim_can_only_move_to_new(auth_client, wanted):
    cid = one_claim(auth_client, "Denied - Final")
    r = set_status(auth_client, cid, wanted)
    assert r.status_code == 400, r.text
    assert auth_client.get(f"/api/claims/{cid}").json()["status"] == "Denied - Final"


@pytest.mark.parametrize("current", ["In Review", "Appealed", "Paid"])
def test_only_denied_claims_can_move_to_new(auth_client, current):
    cid = one_claim(auth_client, current)
    r = set_status(auth_client, cid, "New", reopen_reason="Payer asked us to resubmit")
    assert r.status_code == 400, r.text
    assert auth_client.get(f"/api/claims/{cid}").json()["status"] == current


@pytest.mark.parametrize("reason", [None, "", "   \n  "])
def test_reopening_needs_a_reason(auth_client, reason):
    cid = one_claim(auth_client, "Denied - Final")
    r = set_status(auth_client, cid, "New", reopen_reason=reason)
    assert r.status_code == 400, r.text
    assert "reopen_reason" in r.json()["detail"]
    claim = auth_client.get(f"/api/claims/{cid}").json()
    assert (claim["status"], claim["reopen_reason"]) == ("Denied - Final", None)


def test_reopening_a_denied_claim_saves_the_reason(auth_client):
    cid = one_claim(auth_client, "Denied - Final")
    assert auth_client.get(f"/api/claims/{cid}").json()["reopen_reason"] is None

    r = set_status(auth_client, cid, "New", reopen_reason="  New medical records   from the hospital ")
    assert r.status_code == 200, r.text
    assert (r.json()["status"], r.json()["reopen_reason"]) == ("New", "New medical records from the hospital")
    assert auth_client.get(f"/api/claims/{cid}").json()["reopen_reason"] == "New medical records from the hospital"

    # Later status changes keep the reason; the open claim can carry on as usual.
    assert set_status(auth_client, cid, "In Review").status_code == 200
    assert auth_client.get(f"/api/claims/{cid}").json()["reopen_reason"] == "New medical records from the hospital"


def test_hospital_resend_overwrites_status_without_these_rules(auth_client):
    cid = one_claim(auth_client, "Denied - Final")
    assert one_claim(auth_client, "New") == cid  # resend: Denied - Final -> New, no reason needed
    assert auth_client.get(f"/api/claims/{cid}").json()["status"] == "New"
    assert one_claim(auth_client, "Paid") == cid  # resend: -> Paid
    assert auth_client.get(f"/api/claims/{cid}").json()["status"] == "Paid"


# --- payments -----------------------------------------------------------------------------

def test_import_sample_payments(loaded, load_csv):
    res = load_csv("payments")
    assert (res["total_rows"], res["created"], res["skipped"], res["duplicates_merged"]) == (16, 13, 1, 2)
    assert any("No claim H02/7837256" in i["message"] for i in res["issues"])

    again = load_csv("payments")
    assert (again["created"], again["unchanged"]) == (0, 13)


def test_claim_payments_newest_first(loaded, load_csv):
    load_csv("payments")
    cid = claim_id(loaded, "H03", "8148451")
    pays = loaded.get(f"/api/claims/{cid}/payments").json()
    assert [p["reference"] for p in pays] == ["PMT-242996", "PMT-242983"]  # 11/12 before 10/31
    assert pays[0]["amount"] == 5704.51

    # 0001895285 in payments.csv maps to claim 1895285
    cid = claim_id(loaded, "H02", "1895285")
    assert [p["amount"] for p in loaded.get(f"/api/claims/{cid}/payments").json()] == [900.0]


# --- activities ---------------------------------------------------------------------------

def test_import_sample_activities_idempotent(loaded, load_csv):
    res = load_csv("activities")
    assert (res["total_rows"], res["created"], res["skipped"]) == (135, 135, 0)
    assert load_csv("activities")["unchanged"] == 135

    # 437517A / 437517a / "  001895285" all attach to the right claim
    cid = claim_id(loaded, "H07", "437517A")
    acts = loaded.get(f"/api/claims/{cid}/activities").json()
    assert len(acts) == 4
    dates = [a["activity_date"] for a in acts]
    assert dates == sorted(dates, reverse=True)  # newest first
    assert all(a["editable"] is False for a in acts)  # imported = read-only


def test_log_and_correct_activity(loaded):
    cid = claim_id(loaded, "H08", "6362939")
    r = loaded.post(f"/api/claims/{cid}/activities", json={"type": "email", "note": "  Sent appeal letter  "})
    assert r.status_code == 201
    act = r.json()
    assert (act["type"], act["note"], act["author"], act["editable"]) == ("Email", "Sent appeal letter", "T", True)
    assert act["activity_date"] == date.today().isoformat() and act["edited_at"] is None

    r = loaded.patch(f"/api/activities/{act['id']}", json={"type": "Chat", "note": "Sent appeal via portal chat"})
    assert r.status_code == 200
    fixed = r.json()
    assert (fixed["type"], fixed["note"]) == ("Chat", "Sent appeal via portal chat")
    assert fixed["edited_at"] is not None


def test_activity_validation(loaded):
    cid = claim_id(loaded, "H08", "6362939")
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    assert loaded.post(f"/api/claims/{cid}/activities", json={"type": "Call", "note": "x", "activity_date": tomorrow}).status_code == 422
    assert loaded.post(f"/api/claims/{cid}/activities", json={"type": "Fax", "note": "x"}).status_code == 422
    assert loaded.post(f"/api/claims/{cid}/activities", json={"type": "Call", "note": "   "}).status_code == 422
    assert loaded.post("/api/claims/99999/activities", json={"type": "Call", "note": "x"}).status_code == 404


def test_cannot_correct_someone_elses_or_imported_activity(loaded, load_csv):
    cid = claim_id(loaded, "H07", "437517A")
    load_csv("activities")
    imported = loaded.get(f"/api/claims/{cid}/activities").json()[0]
    assert loaded.patch(f"/api/activities/{imported['id']}", json={"note": "hacked"}).status_code == 403

    mine = loaded.post(f"/api/claims/{cid}/activities", json={"type": "Note", "note": "mine"}).json()
    # second analyst
    from fastapi.testclient import TestClient
    from app.main import app
    other = TestClient(app)
    tok = other.post("/api/auth/signup", json={"email": "o@example.com", "full_name": "O", "password": "password123"}).json()["access_token"]
    other.headers["Authorization"] = f"Bearer {tok}"
    assert other.patch(f"/api/activities/{mine['id']}", json={"note": "edit"}).status_code == 403
    assert other.get(f"/api/claims/{cid}/activities").json()[0]["editable"] is False


def test_endpoints_require_auth(client):
    assert client.get("/api/claims/1").status_code == 401
    assert client.get("/api/claims/1/payments").status_code == 401
    assert client.post("/api/claims/1/activities", json={"type": "Call", "note": "x"}).status_code == 401
    assert client.patch("/api/activities/1", json={"note": "x"}).status_code == 401


@pytest.mark.parametrize("path", ["/api/payments/import", "/api/activities/import", "/api/accounts/import"])
def test_only_claims_can_be_uploaded(auth_client, path):
    # No bulk upload for these. (PUT /api/payments/import reaches PUT /api/payments/{reference} with
    # reference "import", which rejects a file upload because its body isn't a JSON payment: 400.)
    assert upload(auth_client, path, "a,b\n1,2").status_code in (400, 404, 405)
    assert auth_client.get("/api/payments").json() == []
