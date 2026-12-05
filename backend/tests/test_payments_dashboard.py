from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parents[2] / "data"


def upload(client, path: str, name: str):
    return client.put(path, files={"file": (name, (DATA / name).read_bytes(), "text/csv")})


@pytest.fixture
def loaded(auth_client):
    upload(auth_client, "/api/claims/import", "claims.csv")
    upload(auth_client, "/api/accounts/import", "accounts.csv")
    upload(auth_client, "/api/payments/import", "payments.csv")
    return auth_client


def test_accounts_import_idempotent(auth_client):
    r = upload(auth_client, "/api/accounts/import", "accounts.csv").json()
    assert (r["created"], r["skipped"]) == (8, 0)
    assert upload(auth_client, "/api/accounts/import", "accounts.csv").json()["unchanged"] == 8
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
