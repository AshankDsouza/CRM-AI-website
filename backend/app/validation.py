"""Validation layer for the single-record write endpoints (PUT claim, PUT payment).

The rules come from validation_rules.md. They run on the raw JSON body *before* the Pydantic model is built,
so every problem is reported together as 400 Bad Request with one entry per problem:

    {"detail": [{"loc": ["body", "denial_date"], "msg": "denial_date is required", "type": "required"}, ...]}

That is the same shape FastAPI uses for its 422 errors, so clients can show both the same way. Anything the
rules don't cover but the model rejects (e.g. a too-long patient_ref) is also reported as 400 in this shape.
"""

import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, TypeVar

from fastapi import HTTPException, Request, status
from pydantic import BaseModel, ValidationError

from .claims.normalize import normalize_account_id, normalize_claim_number
from .claims.schemas import ClaimIn, ClaimStatus, _match_enum
from .payments.schemas import PaymentIn

ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
STATUS_VALUES = ", ".join(s.value for s in ClaimStatus)

Error = dict[str, Any]
M = TypeVar("M", bound=BaseModel)


def _error(field: str | None, msg: str, kind: str, where: str = "body") -> Error:
    return {"loc": [where, field] if field else [where], "msg": msg, "type": kind}


def _bad_request(errors: list[Error]) -> HTTPException:
    return HTTPException(status.HTTP_400_BAD_REQUEST, detail=errors)


def _is_blank(value: object) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


class _Checker:
    """Collects errors for one body so that all of them are reported at once."""

    def __init__(self, body: dict[str, Any]) -> None:
        self.body = body
        self.errors: list[Error] = []

    def fail(self, field: str | None, msg: str, kind: str = "business_rule", where: str = "body") -> None:
        self.errors.append(_error(field, msg, kind, where))

    def required(self, field: str) -> bool:
        """Rules 1-6, 10-13: the field must be present and not null/blank."""
        if _is_blank(self.body.get(field)):
            self.fail(field, f"{field} is required", "required")
            return False
        return True

    def date(self, field: str, required: bool) -> date | None:
        """Rule 15: dates must be YYYY-MM-DD strings that name a real day."""
        value = self.body.get(field)
        if _is_blank(value):
            if required:
                self.fail(field, f"{field} is required", "required")
            return None
        if isinstance(value, str) and ISO_DATE.fullmatch(value.strip()):
            try:
                return date.fromisoformat(value.strip())
            except ValueError:
                pass
        self.fail(field, f"{field} must be a valid date in YYYY-MM-DD format", "date_format")
        return None

    def timestamp(self, field: str) -> None:
        """Rule 15 for the optional timestamp: ISO 8601, e.g. 2026-08-06T10:00."""
        value = self.body.get(field)
        if _is_blank(value):
            return
        if isinstance(value, str):
            try:
                datetime.fromisoformat(value.strip())
                return
            except ValueError:
                pass
        self.fail(field, f"{field} must be a valid ISO 8601 timestamp, e.g. 2026-08-06T10:00", "date_format")

    def amount(self, field: str, required: bool) -> Decimal | None:
        value = self.body.get(field)
        if _is_blank(value):
            if required:
                self.fail(field, f"{field} is required", "required")
            return None
        if not isinstance(value, bool) and isinstance(value, (int, float, str)):
            try:
                number = Decimal(str(value).strip())
                if number.is_finite():
                    return number
            except InvalidOperation:
                pass
        self.fail(field, f"{field} must be a number", "number")
        return None


def validate_claim(account_id: str, claim_number: str, body: dict[str, Any]) -> list[Error]:
    """Rules 1-9, 14, 15, 17 for PUT /api/claims/{account_id}/{claim_number}."""
    c = _Checker(body)

    if not normalize_account_id(account_id):
        c.fail("account_id", "account_id is required", "required", where="path")
    if not normalize_claim_number(claim_number):  # rule 6
        c.fail("claim_number", "claim_number is required", "required", where="path")

    c.required("payer_name")  # rule 1
    service = c.date("date_of_service", required=True)  # rule 4 (service_date)
    denial = c.date("denial_date", required=True)  # rule 2
    received = c.date("denial_received_date", required=True)  # rule 3
    c.date("next_follow_up", required=False)
    c.timestamp("created_at")

    billed = c.amount("billed_amount", required=True)  # rule 5
    expected = c.amount("expected_amount", required=True)
    if billed is not None and billed <= 0:  # rule 9
        c.fail("billed_amount", "billed_amount must be greater than 0")
    elif billed is not None and expected is not None and expected > billed:  # rule 14
        c.fail("expected_amount", "expected_amount must not exceed billed_amount")

    if service and denial and denial < service:  # rule 8
        c.fail("denial_date", "denial_date cannot be before date_of_service")
    if denial and received and received < denial:  # rule 7
        c.fail("denial_received_date", "denial_received_date cannot be before denial_date")

    if c.required("status") and not isinstance(_match_enum(ClaimStatus, body["status"]), ClaimStatus):  # rule 17
        c.fail("status", f"status must be one of: {STATUS_VALUES}", "enum")

    return c.errors


def validate_payment(body: dict[str, Any], today: date | None = None) -> list[Error]:
    """Rules 10-13, 15, 16 for PUT /api/payments/{reference}."""
    c = _Checker(body)
    c.required("account_id")  # rule 10
    if c.required("claim_number") and not normalize_claim_number(str(body["claim_number"])):  # rule 11
        c.fail("claim_number", "claim_number is required", "required")
    c.amount("amount", required=True)  # rule 12 (payment_amount)
    paid_on = c.date("payment_date", required=True)  # rules 13, 15
    if paid_on and paid_on > (today or date.today()):  # rule 16
        c.fail("payment_date", "payment_date cannot be in the future")
    return c.errors


# --- FastAPI glue --------------------------------------------------------------------------

async def _json_object(request: Request) -> dict[str, Any]:
    try:
        body = await request.json()
    except ValueError:
        raise _bad_request([_error(None, "Request body must be valid JSON", "json_invalid")]) from None
    if not isinstance(body, dict):
        raise _bad_request([_error(None, "Request body must be a JSON object", "json_type")])
    return body


def _build(model: type[M], body: dict[str, Any]) -> M:
    try:
        return model.model_validate(body)
    except ValidationError as e:
        raise _bad_request([
            _error(".".join(str(p) for p in err["loc"]) or None, err["msg"], err["type"]) for err in e.errors()
        ]) from None


@dataclass
class ValidClaim:
    account_id: str
    claim_number: str
    data: ClaimIn


async def valid_claim(account_id: str, claim_number: str, request: Request) -> ValidClaim:
    body = await _json_object(request)
    if errors := validate_claim(account_id, claim_number, body):
        raise _bad_request(errors)
    return ValidClaim(normalize_account_id(account_id), normalize_claim_number(claim_number), _build(ClaimIn, body))


async def valid_payment(request: Request) -> PaymentIn:
    body = await _json_object(request)
    if errors := validate_payment(body):
        raise _bad_request(errors)
    return _build(PaymentIn, body)


def json_body_docs(model: type[BaseModel]) -> dict[str, Any]:
    """openapi_extra for a route that reads its body through one of the dependencies above, so /docs still
    shows the body schema. Nested types (ClaimStatus) are already registered by the response models."""
    schema = model.model_json_schema(ref_template="#/components/schemas/{model}")
    schema.pop("$defs", None)
    return {
        "requestBody": {"required": True, "content": {"application/json": {"schema": schema}}},
        "responses": {"400": {"description": "The body breaks a validation rule; `detail` lists every problem"}},
    }
