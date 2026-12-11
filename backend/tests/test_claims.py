from pathlib import Path

import pytest

from app.claims.normalize import normalize_claim_number, parse_amount, parse_date

SAMPLE_CSV = Path(__file__).resolve().parents[2] / "data" / "claims.csv"

HEADER = (
    "account_id,claim_number,patient_ref,payer_name,date_of_service,billed_amount,expected_amount,"
    "denial_date,denial_received_date,denial_reason,status,next_follow_up,created_at\n"
)
ROW = "H01,1234567,PT-1,Acme Health,2026-07-01,100.00,50.00,2026-08-01,2026-08-05,Coding mismatch,New,2026-12-01,2026-08-06T10:00\n"


def upload(client, text: str, name: str = "claims.csv"):
    return client.put("/api/claims/import", files={"file": (name, text.encode(), "text/csv")})


def claims_by_key(client) -> dict[str, dict]:
    return {f"{c['account_id']}/{c['claim_number']}": c for c in client.get("/api/claims").json()}


# --- unit: normalisation ---------------------------------------------------------------

@pytest.mark.parametrize("raw,expected", [("  001895285", "1895285"), ("437517a", "437517A"), ("000", "0")])
def test_normalize_claim_number(raw, expected):
    assert normalize_claim_number(raw) == expected


def test_parse_date_both_formats():
    assert str(parse_date("07/21/2026")) == "2026-07-21"
    assert str(parse_date("2026-07-21")) == "2026-07-21"
    assert parse_date("  ") is None
    with pytest.raises(ValueError):
        parse_date("21.07.2026")


def test_parse_amount_currency_formatting():
    assert str(parse_amount('$27,118.42')) == "27118.42"
    with pytest.raises(ValueError):
        parse_amount("abc")


# --- the real sample file --------------------------------------------------------------

def test_import_sample_file(auth_client):
    r = upload(auth_client, SAMPLE_CSV.read_text())
    assert r.status_code == 200, r.text
    result = r.json()
    assert result["total_rows"] == 65
    assert result["duplicates_merged"] == 2
    assert result["created"] == 63
    assert result["skipped"] == 0

    claims = claims_by_key(auth_client)
    assert len(claims) == 63

    # 437517A / 437517a: keep the newer created_at (Denied - Final, 2026-09-28)
    assert claims["H07/437517A"]["status"] == "Denied - Final"
    # "  001895285" merges into 1895285; newer row (Appealed, 2026-07-14) wins
    assert claims["H02/1895285"]["status"] == "Appealed"
    assert claims["H02/1895285"]["expected_amount"] == 6588.13
    # Same claim number on two accounts = two different claims
    assert claims["H01/7837256"]["patient_ref"] == "PT-61198"
    assert claims["H04/7837256"]["patient_ref"] == "PT-46391"
    # Cleaning
    assert claims["H05/5918666"]["billed_amount"] == 27118.42
    assert claims["H03/8148451"]["payer_name"] == "Pioneer Mutual Health"
    assert claims["H03/8148451"]["date_of_service"] == "2026-07-21"
    assert claims["H03/6375514"]["payer_name"] == "Bluebonnet Employee Health"
    assert claims["H02/8629464"]["payer_name"] is None
    assert claims["H03/8074056"]["denial_received_date"] is None  # 01/01/1900 placeholder
    assert claims["H01/4582760"]["denial_received_date"] is None  # 1999-01-01 placeholder

    messages = " ".join(i["message"] for i in result["issues"])
    assert "placeholder" in messages
    assert "before date_of_service" in messages


def test_reupload_is_idempotent(auth_client):
    text = SAMPLE_CSV.read_text()
    upload(auth_client, text)
    result = upload(auth_client, text).json()
    assert (result["created"], result["updated"], result["unchanged"]) == (0, 0, 63)


def test_upload_updates_existing(auth_client):
    upload(auth_client, HEADER + ROW)
    result = upload(auth_client, HEADER + ROW.replace(",New,", ",Appealed,")).json()
    assert (result["created"], result["updated"]) == (0, 1)
    assert claims_by_key(auth_client)["H01/1234567"]["status"] == "Appealed"


def test_bad_rows_skipped_good_rows_imported(auth_client):
    bad = ROW.replace("1234567", "7654321").replace(",New,", ",Bogus,")
    result = upload(auth_client, HEADER + ROW + bad).json()
    assert (result["created"], result["skipped"]) == (1, 1)
    errors = [i for i in result["issues"] if i["level"] == "error"]
    assert errors[0]["line"] == 3 and "status" in errors[0]["message"]


def test_missing_column_rejected(auth_client):
    r = upload(auth_client, "account_id,claim_number\nH01,1\n")
    assert r.status_code == 400
    assert "Missing required column" in r.json()["detail"]


def test_empty_and_non_utf8_rejected(auth_client):
    assert upload(auth_client, "").status_code == 400
    r = auth_client.put("/api/claims/import", files={"file": ("x.csv", b"\xff\xfe\x00bad", "text/csv")})
    assert r.status_code == 400


# --- single-claim PUT ------------------------------------------------------------------

BODY = {
    "patient_ref": "PT-9",
    "payer_name": "  Acme   Health ",
    "date_of_service": "2026-07-01",
    "denial_date": "2026-08-01",
    "denial_received_date": "2026-08-05",
    "billed_amount": "100.10",
    "expected_amount": 50,
    "status": "in review",
}


def test_put_creates_then_updates(auth_client):
    r = auth_client.put("/api/claims/h09/000555", json=BODY)
    assert r.status_code == 201
    c = r.json()
    assert (c["account_id"], c["claim_number"], c["payer_name"], c["status"]) == ("H09", "555", "Acme Health", "In Review")
    assert c["billed_amount"] == 100.10

    r = auth_client.put("/api/claims/H09/555", json={**BODY, "status": "Paid"})
    assert r.status_code == 200
    assert r.json()["status"] == "Paid"
    assert len(auth_client.get("/api/claims").json()) == 1


def test_put_validates(auth_client):
    assert auth_client.put("/api/claims/H09/1", json={**BODY, "billed_amount": -1}).status_code == 400
    assert auth_client.put("/api/claims/H09/1", json={**BODY, "status": "Nope"}).status_code == 400


def test_claims_require_auth(client):
    assert client.get("/api/claims").status_code == 401
    assert client.put("/api/claims/H01/1", json=BODY).status_code == 401
    assert upload(client, HEADER + ROW).status_code == 401


# --- listing: filter + priority order ----------------------------------------------------

def test_list_returns_every_claim_ordered_by_denial_received_date(auth_client):
    upload(auth_client, SAMPLE_CSV.read_text())

    everything = auth_client.get("/api/claims").json()
    assert len(everything) == 63
    received = [c["denial_received_date"] for c in everything if c["denial_received_date"]]
    assert received == sorted(received)  # oldest letter = fewest days left to appeal = highest priority


def test_same_deadline_ties_broken_by_most_money_still_owed(auth_client, load_csv):
    """Same received date: the claim with more money outstanding comes first. Outstanding counts payments,
    so a big claim that is mostly paid ranks below a smaller unpaid one."""
    big = ROW.replace("1234567", "1111111").replace(",50.00,", ",900.00,")    # expects $900
    small = ROW.replace("1234567", "2222222").replace(",50.00,", ",300.00,")  # expects $300, unpaid
    upload(auth_client, HEADER + big + small)
    assert [c["claim_number"] for c in auth_client.get("/api/claims").json()] == ["1111111", "2222222"]

    load_csv("payments", "account_id,claim_number,payment_date,amount,reference\n"
                         "H01,1111111,2026-11-20,800.00,PMT-1\n")  # $100 still owed on the big claim
    claims = auth_client.get("/api/claims").json()
    assert [(c["claim_number"], c["outstanding"]) for c in claims] == [("2222222", 300.0), ("1111111", 100.0)]
    assert auth_client.get(f"/api/claims/{claims[1]['id']}").json()["outstanding"] == 100.0


def test_deadline_beats_money_owed(auth_client):
    """A sooner deadline comes first even when a later-deadline claim is owed far more."""
    soon_small = ROW.replace("1234567", "1111111").replace(",50.00,", ",10.00,")  # received 08-05, $10 owed
    later_big = (ROW.replace("1234567", "2222222").replace(",50.00,", ",9000.00,")
                 .replace("2026-08-01,2026-08-05", "2026-08-01,2026-08-20"))       # received 08-20, $9000 owed
    upload(auth_client, HEADER + later_big + soon_small)
    claims = auth_client.get("/api/claims").json()
    assert [(c["claim_number"], c["outstanding"]) for c in claims] == [("1111111", 10.0), ("2222222", 9000.0)]


def test_claims_without_denial_date_sort_last(auth_client):
    upload(auth_client, HEADER + ROW.replace("2026-08-01,2026-08-05", ",")  # no denial dates
           + ROW.replace("1234567", "2222222").replace("2026-08-01", "2026-07-15"))
    order = [c["claim_number"] for c in auth_client.get("/api/claims").json()]
    assert order == ["2222222", "1234567"]
