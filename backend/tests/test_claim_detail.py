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
