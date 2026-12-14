"""FastAPI backend bridge for the Job Offer Evaluation Tool (BTS-21)."""

from __future__ import annotations

import json
import math
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from Offer import Offer
from scoring import DEFAULT_WEIGHTS, evaluate_offer_detailed

MAX_OFFERS = 10
WEIGHT_SUM_EXPECTED = 100.0
WEIGHT_SUM_TOLERANCE = 0.01

ALLOWED_ROLES = ("full", "part")
ALLOWED_REMOTE_POLICIES = ("remote", "hybrid", "onsite")


class ApiValidationError(Exception):
    """Structured HTTP 400 validation error matching the locked API contract."""

    def __init__(
        self,
        code: str,
        message: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details if details is not None else {}


app = FastAPI(
    title="Job Offer Evaluation API",
    description="REST API bridge exposing the weighted job offer scoring engine.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(ApiValidationError)
async def api_validation_error_handler(
    _request: Request, exc: ApiValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content={
            "error": exc.code,
            "message": exc.message,
            "details": exc.details,
        },
    )


@app.exception_handler(RequestValidationError)
async def request_validation_error_handler(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content={
            "error": "VALIDATION_ERROR",
            "message": "Invalid request payload.",
            "details": {"errors": exc.errors()},
        },
    )


def _safe_json_value(value: Any) -> Any:
    """Convert non-finite floats to strings so error details remain JSON-compliant."""
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    return value


def _parse_optional_nonneg_int(
    offer_dict: Dict[str, Any], field: str, index: int
) -> Optional[int]:
    value = offer_dict.get(field)
    if value is None or value == "":
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise ApiValidationError(
            code="INVALID_OFFER",
            message=(
                f"Offer at index {index} has invalid '{field}': "
                "must be a non-negative integer, null, or empty string."
            ),
            details={
                "index": index,
                "field": field,
                "received": _safe_json_value(value),
            },
        )
    if value < 0:
        raise ApiValidationError(
            code="INVALID_OFFER",
            message=(
                f"Offer at index {index} has invalid '{field}': "
                "must be a non-negative integer (>= 0)."
            ),
            details={
                "index": index,
                "field": field,
                "received": value,
            },
        )
    return value


def _parse_optional_enum_str(
    offer_dict: Dict[str, Any],
    field: str,
    allowed: tuple[str, ...],
    index: int,
) -> Optional[str]:
    value = offer_dict.get(field)
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise ApiValidationError(
            code="INVALID_OFFER",
            message=(
                f"Offer at index {index} has invalid '{field}': "
                f"must be one of {', '.join(allowed)}, null, or empty string."
            ),
            details={
                "index": index,
                "field": field,
                "received": _safe_json_value(value),
                "allowed_values": list(allowed),
            },
        )
    normalized = value.strip().lower()
    if normalized not in allowed:
        raise ApiValidationError(
            code="INVALID_OFFER",
            message=(
                f"Offer at index {index} has invalid '{field}': "
                f"must be one of {', '.join(allowed)}."
            ),
            details={
                "index": index,
                "field": field,
                "received": value,
                "allowed_values": list(allowed),
            },
        )
    return normalized


def _validate_offer(offer_item: Any, index: int) -> Offer:
    if not isinstance(offer_item, dict):
        raise ApiValidationError(
            code="INVALID_OFFER",
            message=f"Offer at index {index} must be a JSON object.",
            details={
                "index": index,
                "received_type": type(offer_item).__name__,
            },
        )

    company_raw = offer_item.get("Company_name")
    if not isinstance(company_raw, str) or not company_raw.strip():
        raise ApiValidationError(
            code="INVALID_OFFER",
            message=(
                f"Offer at index {index} must include a non-empty string "
                "'Company_name'."
            ),
            details={
                "index": index,
                "field": "Company_name",
                "received": _safe_json_value(company_raw),
            },
        )
    company_name = company_raw.strip()

    base_pay = _parse_optional_nonneg_int(offer_item, "Base_pay", index)
    bonus = _parse_optional_nonneg_int(offer_item, "Bonus", index)
    pto_days = _parse_optional_nonneg_int(offer_item, "PTO_days", index)

    health_raw = offer_item.get("Health_coverage")
    if health_raw is None or health_raw == "":
        health_coverage: Optional[bool] = None
    elif isinstance(health_raw, bool):
        health_coverage = health_raw
    else:
        raise ApiValidationError(
            code="INVALID_OFFER",
            message=(
                f"Offer at index {index} has invalid 'Health_coverage': "
                "must be a boolean, null, or empty string."
            ),
            details={
                "index": index,
                "field": "Health_coverage",
                "received": _safe_json_value(health_raw),
            },
        )

    role = _parse_optional_enum_str(offer_item, "Role", ALLOWED_ROLES, index)
    remote_policy = _parse_optional_enum_str(
        offer_item, "Remote_policy", ALLOWED_REMOTE_POLICIES, index
    )

    return Offer(
        Company_name=company_name,
        Base_pay=base_pay,
        Bonus=bonus,
        Health_coverage=health_coverage,
        PTO_days=pto_days,
        Role=role,
        Remote_policy=remote_policy,
    )


def _validate_offers(payload: Dict[str, Any]) -> List[Offer]:
    if "offers" not in payload:
        raise ApiValidationError(
            code="VALIDATION_ERROR",
            message="Missing required field 'offers'.",
            details={"field": "offers"},
        )

    offers_raw = payload["offers"]
    if not isinstance(offers_raw, list):
        raise ApiValidationError(
            code="VALIDATION_ERROR",
            message="Field 'offers' must be a JSON list.",
            details={
                "field": "offers",
                "received_type": type(offers_raw).__name__,
            },
        )

    if len(offers_raw) == 0:
        raise ApiValidationError(
            code="EMPTY_OFFERS",
            message="At least one job offer is required for comparison.",
            details={"received": 0, "min_allowed": 1},
        )

    if len(offers_raw) > MAX_OFFERS:
        raise ApiValidationError(
            code="TOO_MANY_OFFERS",
            message=(
                f"Too many offers provided ({len(offers_raw)}). "
                f"Maximum allowed is {MAX_OFFERS}."
            ),
            details={"received": len(offers_raw), "max_allowed": MAX_OFFERS},
        )

    return [_validate_offer(item, idx) for idx, item in enumerate(offers_raw)]


def _validate_weights(payload: Dict[str, Any]) -> Dict[str, float]:
    weights_raw = payload.get("weights")
    if weights_raw is None:
        return {k: float(v) for k, v in DEFAULT_WEIGHTS.items()}

    if not isinstance(weights_raw, dict):
        raise ApiValidationError(
            code="VALIDATION_ERROR",
            message="Field 'weights' must be a JSON object or null.",
            details={
                "field": "weights",
                "received_type": type(weights_raw).__name__,
            },
        )

    # 1. Check unknown keys first
    unknown_keys = [k for k in weights_raw if k not in DEFAULT_WEIGHTS]
    if unknown_keys:
        raise ApiValidationError(
            code="INVALID_WEIGHT_KEYS",
            message=f"Unknown weight key(s): {', '.join(str(k) for k in unknown_keys)}.",
            details={
                "unknown_keys": unknown_keys,
                "allowed_keys": list(DEFAULT_WEIGHTS.keys()),
            },
        )

    # 2. Check value types (int or float, not bool, finite)
    invalid_values: Dict[str, Any] = {}
    for key, val in weights_raw.items():
        if (
            isinstance(val, bool)
            or not isinstance(val, (int, float))
            or not math.isfinite(float(val))
        ):
            invalid_values[key] = _safe_json_value(val)

    if invalid_values:
        raise ApiValidationError(
            code="INVALID_WEIGHT_VALUE",
            message=(
                "Weight values must be finite numbers (int or float, not boolean)."
            ),
            details={"invalid_keys": invalid_values},
        )

    # 3. Check negative values
    negative_keys = {k: v for k, v in weights_raw.items() if float(v) < 0}
    if negative_keys:
        raise ApiValidationError(
            code="NEGATIVE_WEIGHT",
            message="Weight values cannot be negative.",
            details={"negative_keys": negative_keys},
        )

    # 4. Check sum == 100%
    total = sum(float(v) for v in weights_raw.values())
    if abs(total - WEIGHT_SUM_EXPECTED) > WEIGHT_SUM_TOLERANCE:
        raise ApiValidationError(
            code="INVALID_WEIGHT_SUM",
            message=(
                f"Weights must sum to {WEIGHT_SUM_EXPECTED}%, "
                f"but received {round(total, 4)}%."
            ),
            details={
                "sum": round(total, 4),
                "expected": WEIGHT_SUM_EXPECTED,
            },
        )

    return {k: float(weights_raw.get(k, 0.0)) for k in DEFAULT_WEIGHTS}


@app.get("/health")
async def health_check() -> Dict[str, str]:
    """Health check endpoint."""
    return {"status": "ok"}


@app.post("/api/compare")
async def compare_offers(request: Request) -> Dict[str, Any]:
    """Score and rank up to 10 job offers using default or custom weights."""
    raw_body = await request.body()
    if not raw_body or not raw_body.strip():
        raise ApiValidationError(
            code="VALIDATION_ERROR",
            message="Request body is required and must be valid JSON.",
            details={},
        )

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ApiValidationError(
            code="VALIDATION_ERROR",
            message="Malformed JSON in request body.",
            details={"reason": str(exc)},
        )

    if not isinstance(payload, dict):
        raise ApiValidationError(
            code="VALIDATION_ERROR",
            message="Request body must be a JSON object.",
            details={"received_type": type(payload).__name__},
        )

    validated_offers = _validate_offers(payload)
    active_weights = _validate_weights(payload)

    evaluated = [
        evaluate_offer_detailed(offer_obj, active_weights)
        for offer_obj in validated_offers
    ]

    # Sort highest-to-lowest by score_float descending; Python's sort is stable
    # so ties preserve input order.
    evaluated.sort(key=lambda item: item["score_float"], reverse=True)

    results = [
        {
            "rank": rank,
            "Company_name": detail["Company_name"],
            "Role": detail["Role"],
            "score": detail["score"],
            "score_float": detail["score_float"],
            "category_breakdown": detail["weighted_breakdown"],
            "normalized_values": detail["normalized_values"],
        }
        for rank, detail in enumerate(evaluated, start=1)
    ]

    return {
        "offer_count": len(results),
        "weights_used": active_weights,
        "results": results,
    }
