import json
import re

import pytest

from app.ai.llm import LLMError, get_chat_client
from app.main import app
from tests.test_ai_summary import DATA, FakeLLM, upload

RANGE = {"start": "2026-09-01", "end": "2026-11-30", "as_of": "2026-11-30"}


@pytest.fixture
def fake_llm():
    fake = FakeLLM(reply="**Recovered** \\$10 mostly from Hospital A via Payer A; Payer B trails.")
    app.dependency_overrides[get_chat_client] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_chat_client, None)


@pytest.fixture
def loaded(auth_client, load_csv):
    load_csv("accounts")
    upload(auth_client, "/api/claims/import", (DATA / "claims.csv").read_text())
    load_csv("payments")
    return auth_client


def sent(fake: FakeLLM) -> str:
    return "\n".join(m["content"] for m in fake.calls[-1])


def test_no_payer_or_payee_identification_is_sent(loaded, fake_llm):
    r = loaded.get("/api/payments/ai-narrative", params=RANGE)
    assert r.status_code == 200, r.text
    text = sent(fake_llm)

    rows = loaded.get("/api/payments", params={"start": RANGE["start"], "end": RANGE["end"]}).json()
    assert rows
    forbidden = set()
    for p in rows:
        forbidden |= {p["reference"], p["claim_number"], p["account_id"], p["payer_name"], p["hospital_name"]}
    forbidden |= {a["hospital_name"] for a in loaded.get("/api/accounts").json()}
    for value in filter(None, forbidden):
        assert value.lower() not in text.lower(), f"{value!r} was sent to the model"
    assert not re.search(r"\d{4}-\d{2}-\d{2}", text), "a calendar date was sent"
    assert not re.search(r"\$\d[\d,]*\.\d\d", text), "an exact (cents) amount was sent"
    assert json.dumps(r.json()["shared_with_ai"], indent=2) in text


def test_aggregates_match_the_dashboard(loaded, fake_llm):
    summary = loaded.get("/api/payments/summary", params=RANGE).json()
    payload = loaded.get("/api/payments/ai-narrative", params=RANGE).json()["shared_with_ai"]
    assert payload["recovered"]["payments"] == summary["range"]["count"]
    assert payload["recovered"]["total"] == f"${round(summary['range']['total']):,}"
    assert [h["hospital"] for h in payload["by_hospital"]] == [
        f"Hospital {chr(65 + i)}" for i in range(len(summary["by_hospital"]))
    ]
    assert len(payload["by_payer"]) == len(summary["by_payer"])
    assert len(payload["over_time"]) == len(summary["over_time"])


def test_labels_are_restored_and_output_cleaned(loaded, fake_llm):
    summary = loaded.get("/api/payments/summary", params=RANGE).json()
    body = loaded.get("/api/payments/ai-narrative", params=RANGE).json()
    top_hospital = summary["by_hospital"][0]["hospital_name"]
    p1, p2 = summary["by_payer"][0]["payer_name"], summary["by_payer"][1]["payer_name"]
    assert body["narrative"] == f"Recovered $10 mostly from {top_hospital} via {p1}; {p2} trails."


def test_filters_are_described_without_names(loaded, fake_llm):
    payer = loaded.get("/api/payments/summary", params=RANGE).json()["by_payer"][0]["payer_name"]
    payload = loaded.get("/api/payments/ai-narrative", params={**RANGE, "payer": payer}).json()["shared_with_ai"]
    assert payload["filters"] == {"hospital": "all hospitals", "payer": "one payer only"}
    assert payer.lower() not in sent(fake_llm).lower()


def test_cached_per_view_and_regenerate(loaded, fake_llm):
    assert loaded.get("/api/payments/ai-narrative", params=RANGE).json()["cached"] is False
    assert loaded.get("/api/payments/ai-narrative", params=RANGE).json()["cached"] is True
    assert len(fake_llm.calls) == 1
    other = {**RANGE, "start": "2026-11-01"}
    assert loaded.get("/api/payments/ai-narrative", params=other).json()["cached"] is False
    assert loaded.post("/api/payments/ai-narrative", params=RANGE).json()["cached"] is False
    assert len(fake_llm.calls) == 3


def test_empty_view_does_not_call_the_model(loaded, fake_llm):
    body = loaded.get("/api/payments/ai-narrative",
                      params={"start": "2020-01-01", "end": "2020-01-31", "as_of": "2026-11-30"}).json()
    assert body["model"] is None and body["shared_with_ai"] is None and "No payments" in body["narrative"]
    assert fake_llm.calls == []


def test_model_errors_are_reported(loaded, fake_llm):
    fake_llm.error = LLMError("The AI model took too long to respond. Try again.", 504)
    r = loaded.get("/api/payments/ai-narrative", params=RANGE)
    assert r.status_code == 504 and "too long" in r.json()["detail"]


def test_requires_login(client):
    assert client.get("/api/payments/ai-narrative").status_code == 401


def test_month_pace_not_compared_in_first_week(loaded, fake_llm):
    early = loaded.get("/api/payments/ai-narrative", params={**RANGE, "end": "2026-12-05", "as_of": "2026-12-05"})
    assert early.json()["shared_with_ai"]["daily_pace_vs_last_month"].startswith("n/a (only 5 days")
    late = loaded.get("/api/payments/ai-narrative", params=RANGE).json()["shared_with_ai"]
    assert re.fullmatch(r"[+-]\d+%", late["daily_pace_vs_last_month"])
