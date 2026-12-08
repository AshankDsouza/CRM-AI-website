from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parents[2] / "data"


def upload(client, path: str, name: str):
    return client.put(path, files={"file": (name, (DATA / name).read_bytes(), "text/csv")})


@pytest.fixture
def loaded(auth_client, load_csv):
    upload(auth_client, "/api/claims/import", "claims.csv")
    load_csv("accounts")
    load_csv("payments")
    return auth_client


def test_accounts_import_idempotent(auth_client, load_csv):
    r = load_csv("accounts")
    assert (r["created"], r["skipped"]) == (8, 0)
    assert load_csv("accounts")["unchanged"] == 8
    accounts = auth_client.get("/api/accounts").json()
    assert accounts[0] == {"account_id": "H01", "hospital_name": "Prairie View Medical Center", "city": "Plano", "state": "TX"}


def test_summary_all_time(loaded):
    s = loaded.get("/api/payments/summary", params={"as_of": "2026-12-05"}).json()
    assert s["range"] == {"total": 104782.69, "count": 13}
    assert s["this_month"]["total"] == 0 and s["this_month"]["start"] == "2026-12-01"
    assert s["last_month"] == {"start": "2026-11-01", "end": "2026-11-30", "total": 99078.19, "count": 12}
    assert sum(b["count"] for b in s["over_time"]) == 13
    top = s["by_hospital"][0]
    assert (top["account_id"], top["hospital_name"], top["total"]) == ("H01", "Prairie View Medical Center", 46855.03)
    assert sum(p["count"] for p in s["by_payer"]) == 13
    assert any(p["payer_name"] is None for p in s["by_payer"])  # claims without a payer are grouped


def test_summary_past_30_days_weekly_buckets(loaded):
    s = loaded.get("/api/payments/summary",
                   params={"start": "2026-11-06", "end": "2026-12-05", "as_of": "2026-12-05"}).json()
    assert s["range"] == {"total": 89717.56, "count": 10}
    assert s["granularity"] == "week"
    starts = [b["start"] for b in s["over_time"]]
    assert starts[0] == "2026-11-06" and s["over_time"][-1]["end"] == "2026-12-05"  # clipped to range
    assert s["over_time"][-1]["total"] == 0  # empty periods are included


def test_summary_long_range_monthly(loaded):
    s = loaded.get("/api/payments/summary", params={"start": "2026-01-01", "end": "2026-12-31"}).json()
    assert s["granularity"] == "month" and len(s["over_time"]) == 12


def test_filters_by_hospital_and_payer(loaded):
    h = loaded.get("/api/payments/summary", params={"account_id": "h03"}).json()
    assert h["range"]["count"] == 4 and [x["account_id"] for x in h["by_hospital"]] == ["H03"]

    p = loaded.get("/api/payments", params={"payer": "Crescent Benefit Plans"}).json()
    assert len(p) == 3 and all(r["payer_name"] == "Crescent Benefit Plans" for r in p)


def test_list_newest_first_with_context(loaded):
    rows = loaded.get("/api/payments").json()
    dates = [r["payment_date"] for r in rows]
    assert dates == sorted(dates, reverse=True)
    assert rows[0]["hospital_name"] and rows[0]["claim_number"]


def test_bad_range_rejected(loaded):
    assert loaded.get("/api/payments", params={"start": "2026-12-01", "end": "2026-11-01"}).status_code == 422


def test_filter_options(loaded):
    o = loaded.get("/api/payments/filter-options").json()
    assert len(o["hospitals"]) == 8 and o["hospitals"][0]["hospital_name"] == "Prairie View Medical Center"
    assert "Lone Star Health Plan" in o["payers"] and len(o["payers"]) == 6


def test_dashboard_requires_auth(client):
    for path in ("/api/payments", "/api/payments/summary", "/api/payments/filter-options", "/api/accounts"):
        assert client.get(path).status_code == 401


# --- saving one payment (PUT /api/payments/{reference}) ------------------------------------

def _one_claim(auth_client):
    header = ("account_id,claim_number,patient_ref,payer_name,date_of_service,billed_amount,expected_amount,"
              "denial_date,denial_received_date,denial_reason,status,next_follow_up,created_at\n")
    row = "H01,1234567,PT-1,Acme Health,2026-07-01,100.00,50.00,2026-08-01,2026-08-05,Coding mismatch,New,2026-12-01,2026-08-06T10:00\n"
    r = auth_client.put("/api/claims/import", files={"file": ("c.csv", (header + row).encode(), "text/csv")})
    assert r.status_code == 200
    return auth_client.get("/api/claims").json()[0]


def test_put_payment_creates_then_updates_by_reference(auth_client):
    claim = _one_claim(auth_client)
    body = {"account_id": "h01", "claim_number": "0001234567", "payment_date": "2026-11-20", "amount": "30.00"}

    r = auth_client.put("/api/payments/ pmt-1", json=body)
    assert r.status_code == 201
    assert (r.json()["reference"], r.json()["amount"], r.json()["claim_id"]) == ("PMT-1", 30.0, claim["id"])

    assert auth_client.put("/api/payments/PMT-1", json=body).status_code == 200  # same again: unchanged
    r = auth_client.put("/api/payments/PMT-1", json={**body, "amount": "45.50"})
    assert r.status_code == 200 and r.json()["amount"] == 45.5
    assert [p["amount"] for p in auth_client.get(f"/api/claims/{claim['id']}/payments").json()] == [45.5]
    assert auth_client.get(f"/api/claims/{claim['id']}").json()["outstanding"] == 4.5


def test_put_payment_rejects_unknown_claim_and_bad_amounts(auth_client):
    _one_claim(auth_client)
    body = {"account_id": "H02", "claim_number": "1234567", "payment_date": "2026-11-20", "amount": "30.00"}
    r = auth_client.put("/api/payments/PMT-1", json=body)
    assert r.status_code == 422 and "No claim H02/1234567" in r.json()["detail"]

    ok = {**body, "account_id": "H01"}
    for amount in ("0", "-5", "1.005", "abc"):
        assert auth_client.put("/api/payments/PMT-1", json={**ok, "amount": amount}).status_code == 422
    assert auth_client.get("/api/payments").json() == []


def test_put_payment_requires_auth(client):
    body = {"account_id": "H01", "claim_number": "1", "payment_date": "2026-11-20", "amount": "1.00"}
    assert client.put("/api/payments/PMT-1", json=body).status_code == 401
