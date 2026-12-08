"""The validation layer (app/validation.py): every rule in validation_rules.md answers 400 Bad Request,
with one entry per problem in `detail`. Numbers in comments refer to the rules in validation_rules.md."""

from datetime import date, timedelta

import pytest

CLAIM = {
    "patient_ref": "PT-1",
    "payer_name": "Acme Health",
    "date_of_service": "2026-07-01",
    "denial_date": "2026-08-01",
    "denial_received_date": "2026-08-05",
    "billed_amount": "100.00",
    "expected_amount": "50.00",
    "status": "New",
}
CLAIM_URL = "/api/claims/H01/1234567"
PAYMENT = {"account_id": "H01", "claim_number": "1234567", "payment_date": "2026-11-20", "amount": "30.00"}
PAYMENT_URL = "/api/payments/PMT-1"


def problems(r) -> dict[str, str]:
    """{field: message} from a 400 response."""
    assert r.status_code == 400, r.text
    return {e["loc"][-1]: e["msg"] for e in r.json()["detail"]}


def put_claim(client, url: str = CLAIM_URL, **changes):
    return client.put(url, json={**CLAIM, **changes})


@pytest.fixture
def with_claim(auth_client):
    assert put_claim(auth_client).status_code == 201
    return auth_client


# --- claims --------------------------------------------------------------------------------

def test_valid_claim_is_accepted(auth_client):
    assert put_claim(auth_client).status_code == 201


@pytest.mark.parametrize("field", [
    "payer_name",  # 1
    "denial_date",  # 2
    "denial_received_date",  # 3
    "date_of_service",  # 4 (service_date)
    "billed_amount",  # 5
])
@pytest.mark.parametrize("empty", [None, "", "   ", "missing"])
def test_claim_required_fields(auth_client, field, empty):
    body = {k: v for k, v in CLAIM.items() if k != field}
    if empty != "missing":
        body[field] = empty
    assert problems(auth_client.put(CLAIM_URL, json=body)) == {field: f"{field} is required"}


def test_claim_number_is_required(auth_client):  # 6
    assert problems(put_claim(auth_client, url="/api/claims/H01/%20%20")) == {"claim_number": "claim_number is required"}


def test_denial_received_date_not_before_denial_date(auth_client):  # 7
    r = put_claim(auth_client, denial_received_date="2026-07-31")
    assert problems(r) == {"denial_received_date": "denial_received_date cannot be before denial_date"}
    assert put_claim(auth_client, denial_received_date=CLAIM["denial_date"]).status_code == 201  # same day is fine


def test_denial_date_not_before_service_date(auth_client):  # 8
    r = put_claim(auth_client, denial_date="2026-06-30", denial_received_date="2026-06-30")
    assert problems(r) == {"denial_date": "denial_date cannot be before date_of_service"}
    same_day = CLAIM["date_of_service"]
    assert put_claim(auth_client, denial_date=same_day, denial_received_date=same_day).status_code == 201


@pytest.mark.parametrize("billed", [0, "0.00", -1, "-100.00"])
def test_billed_amount_must_be_positive(auth_client, billed):  # 9
    r = put_claim(auth_client, billed_amount=billed, expected_amount=0)
    assert problems(r) == {"billed_amount": "billed_amount must be greater than 0"}


@pytest.mark.parametrize("billed", ["abc", True, [100]])
def test_billed_amount_must_be_a_number(auth_client, billed):
    assert problems(put_claim(auth_client, billed_amount=billed)) == {"billed_amount": "billed_amount must be a number"}


def test_expected_amount_must_not_exceed_billed(auth_client):  # 14
    r = put_claim(auth_client, expected_amount="100.01")
    assert problems(r) == {"expected_amount": "expected_amount must not exceed billed_amount"}
    assert put_claim(auth_client, expected_amount="100.00").status_code == 201  # equal is fine


@pytest.mark.parametrize("field", ["date_of_service", "denial_date", "denial_received_date", "next_follow_up"])
@pytest.mark.parametrize("bad", ["07/01/2026", "2026-13-01", "2026-02-30", "20260701", "yesterday", 20260701])
def test_claim_dates_must_be_iso_format(auth_client, field, bad):  # 15
    msg = problems(put_claim(auth_client, **{field: bad}))[field]
    assert msg == f"{field} must be a valid date in YYYY-MM-DD format"


def test_created_at_must_be_a_timestamp(auth_client):  # 15
    assert "created_at" in problems(put_claim(auth_client, created_at="last tuesday"))
    assert put_claim(auth_client, created_at="2026-08-06T10:00").status_code == 201


@pytest.mark.parametrize("bad", ["Lost", "Closed", "", None, 3])
def test_status_must_be_an_expected_value(auth_client, bad):  # 17
    assert "status" in problems(put_claim(auth_client, status=bad))


@pytest.mark.parametrize("ok", ["New", "in review", "  APPEALED ", "Paid", "Denied - Final"])
def test_status_accepts_known_values_in_any_case(auth_client, ok):  # 17
    assert put_claim(auth_client, status=ok).status_code == 201


def test_every_claim_problem_is_reported_at_once(auth_client):
    r = auth_client.put(CLAIM_URL, json={**CLAIM, "payer_name": "", "billed_amount": -5,
                                         "denial_date": "08/01/2026", "status": "Nope"})
    assert set(problems(r)) == {"payer_name", "billed_amount", "denial_date", "status"}


def test_rejected_claim_is_not_saved(auth_client):
    put_claim(auth_client, payer_name=None)
    assert auth_client.get("/api/claims").json() == []


def test_claim_body_must_be_a_json_object(auth_client):
    assert auth_client.put(CLAIM_URL, content=b"not json", headers={"Content-Type": "application/json"}).status_code == 400
    assert auth_client.put(CLAIM_URL, json=[CLAIM]).status_code == 400


def test_model_errors_are_400_too(auth_client):
    """Problems the rules don't cover but the model rejects use the same 400 shape."""
    assert "patient_ref" in problems(put_claim(auth_client, patient_ref=None))


def test_auth_is_checked_before_validation(client):
    assert client.put(CLAIM_URL, json={}).status_code == 401


# --- payments ------------------------------------------------------------------------------

def test_valid_payment_is_accepted(with_claim):
    assert with_claim.put(PAYMENT_URL, json=PAYMENT).status_code == 201


@pytest.mark.parametrize("field", [
    "account_id",  # 10
    "claim_number",  # 11
    "amount",  # 12 (payment_amount)
    "payment_date",  # 13
])
@pytest.mark.parametrize("empty", [None, "", "  ", "missing"])
def test_payment_required_fields(with_claim, field, empty):
    body = {k: v for k, v in PAYMENT.items() if k != field}
    if empty != "missing":
        body[field] = empty
    assert problems(with_claim.put(PAYMENT_URL, json=body)) == {field: f"{field} is required"}


@pytest.mark.parametrize("bad", ["11/20/2026", "2026-11-31", "2026/11/20", "soon"])
def test_payment_date_must_be_iso_format(with_claim, bad):  # 15
    r = with_claim.put(PAYMENT_URL, json={**PAYMENT, "payment_date": bad})
    assert problems(r) == {"payment_date": "payment_date must be a valid date in YYYY-MM-DD format"}


def test_payment_date_cannot_be_in_the_future(with_claim):  # 16
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    r = with_claim.put(PAYMENT_URL, json={**PAYMENT, "payment_date": tomorrow})
    assert problems(r) == {"payment_date": "payment_date cannot be in the future"}
    assert with_claim.put(PAYMENT_URL, json={**PAYMENT, "payment_date": date.today().isoformat()}).status_code == 201


def test_every_payment_problem_is_reported_at_once(with_claim):
    r = with_claim.put(PAYMENT_URL, json={"claim_number": "", "payment_date": "2999-01-01"})
    assert set(problems(r)) == {"account_id", "claim_number", "amount", "payment_date"}
    assert with_claim.get("/api/payments").json() == []


def test_payment_for_unknown_claim_is_still_422(with_claim):
    """A well-formed body for a claim that isn't in the system is not a validation failure."""
    assert with_claim.put(PAYMENT_URL, json={**PAYMENT, "account_id": "H99"}).status_code == 422
