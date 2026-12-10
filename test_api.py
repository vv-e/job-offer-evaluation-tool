"""
Comprehensive API & performance test suite for BTS-21 (FastAPI Bridge).

Covers health checks, single and multi-offer (10-offer) comparisons,
<2s performance SLA, custom and partial priority weights, validation errors
(400 responses with structured error codes), null/extra-field handling,
and CORS headers.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List

import pytest
from fastapi.testclient import TestClient

from api import app
from scoring import DEFAULT_WEIGHTS

client = TestClient(app)

EXPECTED_WEIGHT_KEYS = (
    "Base_pay",
    "Bonus",
    "Health_coverage",
    "PTO_days",
    "Role",
    "Remote_policy",
)

AMAZON_OFFER: Dict[str, Any] = {
    "Company_name": "Amazon",
    "Base_pay": 90000,
    "Bonus": 5000,
    "Health_coverage": True,
    "PTO_days": 20,
    "Role": "full",
    "Remote_policy": "hybrid",
}


def _build_ten_distinct_offers() -> List[Dict[str, Any]]:
    """Return 10 realistic offers in intentionally unsorted order with distinct scores."""
    return [
        {
            "Company_name": "Gamma Systems",
            "Base_pay": 105000,
            "Bonus": 8000,
            "Health_coverage": True,
            "PTO_days": 15,
            "Role": "full",
            "Remote_policy": "hybrid",
        },
        {
            "Company_name": "Apex Cloud",
            "Base_pay": 155000,
            "Bonus": 26000,
            "Health_coverage": True,
            "PTO_days": 25,
            "Role": "full",
            "Remote_policy": "remote",
        },
        {
            "Company_name": "Delta Startup",
            "Base_pay": 75000,
            "Bonus": 0,
            "Health_coverage": False,
            "PTO_days": 10,
            "Role": "full",
            "Remote_policy": "onsite",
        },
        {
            "Company_name": "Beacon AI",
            "Base_pay": 140000,
            "Bonus": 20000,
            "Health_coverage": True,
            "PTO_days": 22,
            "Role": "full",
            "Remote_policy": "remote",
        },
        {
            "Company_name": "Epsilon Retail",
            "Base_pay": 60000,
            "Bonus": 2000,
            "Health_coverage": False,
            "PTO_days": 12,
            "Role": "part",
            "Remote_policy": "onsite",
        },
        {
            "Company_name": "Cobalt FinTech",
            "Base_pay": 130000,
            "Bonus": 18000,
            "Health_coverage": True,
            "PTO_days": 18,
            "Role": "full",
            "Remote_policy": "hybrid",
        },
        {
            "Company_name": "Helios Labs",
            "Base_pay": 95000,
            "Bonus": 10000,
            "Health_coverage": True,
            "PTO_days": 20,
            "Role": "full",
            "Remote_policy": "remote",
        },
        {
            "Company_name": "Iota Media",
            "Base_pay": 85000,
            "Bonus": 4000,
            "Health_coverage": False,
            "PTO_days": 18,
            "Role": "full",
            "Remote_policy": "hybrid",
        },
        {
            "Company_name": "Juno Robotics",
            "Base_pay": 120000,
            "Bonus": 12000,
            "Health_coverage": True,
            "PTO_days": 16,
            "Role": "full",
            "Remote_policy": "onsite",
        },
        {
            "Company_name": "Kappa Consulting",
            "Base_pay": 70000,
            "Bonus": 5000,
            "Health_coverage": True,
            "PTO_days": 14,
            "Role": "part",
            "Remote_policy": "hybrid",
        },
    ]


def _assert_error_response(response, expected_code: str) -> Dict[str, Any]:
    """Assert standard HTTP 400 structured error shape and return parsed JSON."""
    assert response.status_code == 400, (
        f"Expected 400 ({expected_code}), got {response.status_code}: {response.text}"
    )
    body = response.json()
    assert body["error"] == expected_code
    assert isinstance(body["message"], str) and body["message"].strip()
    assert "details" in body and isinstance(body["details"], dict)
    return body


# ---------------------------------------------------------------------------
# 1. Health Check
# ---------------------------------------------------------------------------


def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


# ---------------------------------------------------------------------------
# 2. Single Sample Offer (offer.json / Amazon) with Default Weights
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("weights_payload", [None, "omit"])
def test_single_sample_offer_default_weights(weights_payload):
    offer_json_path = Path(__file__).parent / "offer.json"
    if offer_json_path.exists():
        sample_offer = json.loads(offer_json_path.read_text(encoding="utf-8"))
    else:
        sample_offer = dict(AMAZON_OFFER)

    payload: Dict[str, Any] = {"offers": [sample_offer]}
    if weights_payload is None:
        payload["weights"] = None

    response = client.post("/api/compare", json=payload)
    assert response.status_code == 200, response.text

    body = response.json()
    assert body["offer_count"] == 1
    assert body["weights_used"] == DEFAULT_WEIGHTS
    assert len(body["results"]) == 1

    item = body["results"][0]
    assert item["rank"] == 1
    assert item["Company_name"] == "Amazon"
    assert item["Role"] == "full"
    assert item["score"] == 68
    assert item["score_float"] == 67.5
    assert item["category_breakdown"] == {
        "Base_pay": 24.0,
        "Bonus": 3.0,
        "Health_coverage": 15.0,
        "PTO_days": 8.0,
        "Role": 10.0,
        "Remote_policy": 7.5,
    }
    assert item["normalized_values"] == {
        "Base_pay": 0.6,
        "Bonus": 0.2,
        "Health_coverage": 1.0,
        "PTO_days": 0.8,
        "Role": 1.0,
        "Remote_policy": 0.75,
    }


# ---------------------------------------------------------------------------
# 3. Valid 10-Offer Comparison
# ---------------------------------------------------------------------------


def test_ten_offer_comparison_ranking_and_schema():
    offers = _build_ten_distinct_offers()
    response = client.post("/api/compare", json={"offers": offers})
    assert response.status_code == 200, response.text

    body = response.json()
    assert body["offer_count"] == 10
    assert body["weights_used"] == DEFAULT_WEIGHTS

    results = body["results"]
    assert len(results) == 10

    # Ranks must run 1..10 sequentially
    assert [r["rank"] for r in results] == list(range(1, 11))

    # Results must be sorted strictly highest-to-lowest by score_float
    score_floats = [r["score_float"] for r in results]
    assert score_floats == sorted(score_floats, reverse=True)
    for idx in range(len(score_floats) - 1):
        assert score_floats[idx] > score_floats[idx + 1]

    # All 10 input companies are present and every item has the complete schema
    expected_companies = {o["Company_name"] for o in offers}
    returned_companies = {r["Company_name"] for r in results}
    assert returned_companies == expected_companies

    required_item_keys = {
        "rank",
        "Company_name",
        "Role",
        "score",
        "score_float",
        "category_breakdown",
        "normalized_values",
    }
    for item in results:
        assert required_item_keys.issubset(item.keys())
        assert isinstance(item["score"], int)
        assert 0 <= item["score"] <= 100
        assert isinstance(item["score_float"], (int, float))
        assert 0.0 <= item["score_float"] <= 100.0
        assert set(item["category_breakdown"].keys()) == set(EXPECTED_WEIGHT_KEYS)
        assert set(item["normalized_values"].keys()) == set(EXPECTED_WEIGHT_KEYS)

    # Top offer should be Apex Cloud (at/above all benchmarks -> 100)
    assert results[0]["Company_name"] == "Apex Cloud"
    assert results[0]["score"] == 100


# ---------------------------------------------------------------------------
# 4. Performance Test (< 2.0s for 10 offers)
# ---------------------------------------------------------------------------


def test_ten_offer_comparison_performance_under_2_seconds():
    offers = _build_ten_distinct_offers()
    payload = {"offers": offers, "weights": DEFAULT_WEIGHTS}

    start = time.perf_counter()
    response = client.post("/api/compare", json=payload)
    elapsed = time.perf_counter() - start

    assert response.status_code == 200, response.text
    assert response.json()["offer_count"] == 10
    assert elapsed < 2.0, f"10-offer comparison took {elapsed:.4f}s (limit: 2.0s)"


# ---------------------------------------------------------------------------
# 5. Custom Priority Weights Re-Ranking & Partial Weights
# ---------------------------------------------------------------------------


def test_custom_weights_change_ranking_order():
    offers = [
        {
            "Company_name": "HighPayCorp",
            "Base_pay": 150000,
            "Bonus": 25000,
            "Health_coverage": True,
            "PTO_days": 5,
            "Role": "full",
            "Remote_policy": "onsite",
        },
        {
            "Company_name": "WorkLifeCorp",
            "Base_pay": 90000,
            "Bonus": 2000,
            "Health_coverage": True,
            "PTO_days": 25,
            "Role": "full",
            "Remote_policy": "remote",
        },
    ]

    comp_weights = {
        "Base_pay": 55.0,
        "Bonus": 25.0,
        "Health_coverage": 5.0,
        "PTO_days": 5.0,
        "Role": 5.0,
        "Remote_policy": 5.0,
    }
    worklife_weights = {
        "Base_pay": 10.0,
        "Bonus": 5.0,
        "Health_coverage": 10.0,
        "PTO_days": 35.0,
        "Role": 5.0,
        "Remote_policy": 35.0,
    }

    comp_resp = client.post("/api/compare", json={"offers": offers, "weights": comp_weights})
    assert comp_resp.status_code == 200, comp_resp.text
    comp_results = comp_resp.json()["results"]
    assert comp_results[0]["Company_name"] == "HighPayCorp"
    assert comp_results[0]["rank"] == 1
    assert comp_results[1]["Company_name"] == "WorkLifeCorp"
    assert comp_results[1]["rank"] == 2
    assert comp_results[0]["score_float"] > comp_results[1]["score_float"]

    wl_resp = client.post("/api/compare", json={"offers": offers, "weights": worklife_weights})
    assert wl_resp.status_code == 200, wl_resp.text
    wl_results = wl_resp.json()["results"]
    assert wl_results[0]["Company_name"] == "WorkLifeCorp"
    assert wl_results[0]["rank"] == 1
    assert wl_results[1]["Company_name"] == "HighPayCorp"
    assert wl_results[1]["rank"] == 2
    assert wl_results[0]["score_float"] > wl_results[1]["score_float"]


def test_partial_valid_weights_summing_to_100():
    partial_weights = {"Base_pay": 60, "Remote_policy": 40}
    response = client.post(
        "/api/compare",
        json={"offers": [AMAZON_OFFER], "weights": partial_weights},
    )
    assert response.status_code == 200, response.text

    body = response.json()
    assert body["weights_used"] == {
        "Base_pay": 60.0,
        "Bonus": 0.0,
        "Health_coverage": 0.0,
        "PTO_days": 0.0,
        "Role": 0.0,
        "Remote_policy": 40.0,
    }
    # Amazon: Base_pay norm 0.6 * 60 = 36.0; Remote_policy norm 0.75 * 40 = 30.0 -> 66.0
    result = body["results"][0]
    assert result["score_float"] == 66.0
    assert result["score"] == 66
    assert result["category_breakdown"]["Base_pay"] == 36.0
    assert result["category_breakdown"]["Remote_policy"] == 30.0
    assert result["category_breakdown"]["Bonus"] == 0.0


# ---------------------------------------------------------------------------
# 6. Negative Weight Rejection
# ---------------------------------------------------------------------------


def test_negative_weight_rejected():
    weights = {
        "Base_pay": 110.0,
        "Bonus": -10.0,
        "Health_coverage": 0.0,
        "PTO_days": 0.0,
        "Role": 0.0,
        "Remote_policy": 0.0,
    }
    response = client.post("/api/compare", json={"offers": [AMAZON_OFFER], "weights": weights})
    _assert_error_response(response, "NEGATIVE_WEIGHT")


# ---------------------------------------------------------------------------
# 7. Unknown / Unsupported Weight Key Rejection
# ---------------------------------------------------------------------------


def test_unknown_weight_key_rejected():
    weights = {
        "Base_pay": 40.0,
        "Bonus": 15.0,
        "Health_coverage": 15.0,
        "PTO_days": 10.0,
        "Role": 10.0,
        "Stock_options": 10.0,
    }
    response = client.post("/api/compare", json={"offers": [AMAZON_OFFER], "weights": weights})
    body = _assert_error_response(response, "INVALID_WEIGHT_KEYS")
    assert "unknown_keys" in body["details"]
    assert "Stock_options" in body["details"]["unknown_keys"]


# ---------------------------------------------------------------------------
# 8. Weight Sum & Weight Value Validation
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_weights",
    [
        # Sum < 100 (90)
        {
            "Base_pay": 30.0,
            "Bonus": 15.0,
            "Health_coverage": 15.0,
            "PTO_days": 10.0,
            "Role": 10.0,
            "Remote_policy": 10.0,
        },
        # Sum > 100 (110)
        {
            "Base_pay": 50.0,
            "Bonus": 15.0,
            "Health_coverage": 15.0,
            "PTO_days": 10.0,
            "Role": 10.0,
            "Remote_policy": 10.0,
        },
        # Empty weights dict
        {},
    ],
)
def test_invalid_weight_sum_rejected(bad_weights):
    response = client.post(
        "/api/compare",
        json={"offers": [AMAZON_OFFER], "weights": bad_weights},
    )
    _assert_error_response(response, "INVALID_WEIGHT_SUM")


@pytest.mark.parametrize("bad_value", ["40", True, None])
def test_invalid_weight_value_rejected(bad_value):
    weights: Dict[str, Any] = {
        "Base_pay": bad_value,
        "Bonus": 15.0,
        "Health_coverage": 15.0,
        "PTO_days": 10.0,
        "Role": 10.0,
        "Remote_policy": 10.0,
    }
    response = client.post(
        "/api/compare",
        json={"offers": [AMAZON_OFFER], "weights": weights},
    )
    _assert_error_response(response, "INVALID_WEIGHT_VALUE")


# ---------------------------------------------------------------------------
# 9. Offer Count & Payload Validation
# ---------------------------------------------------------------------------


def test_eleven_offers_rejected():
    offers = _build_ten_distinct_offers() + [dict(AMAZON_OFFER)]
    assert len(offers) == 11
    response = client.post("/api/compare", json={"offers": offers})
    _assert_error_response(response, "TOO_MANY_OFFERS")


def test_zero_offers_rejected():
    response = client.post("/api/compare", json={"offers": []})
    _assert_error_response(response, "EMPTY_OFFERS")


def test_missing_offers_field_rejected():
    response = client.post("/api/compare", json={})
    _assert_error_response(response, "VALIDATION_ERROR")


# ---------------------------------------------------------------------------
# 10. Offer Field Validation, Null/Optional Fields & Extra Metadata
# ---------------------------------------------------------------------------


def test_offer_with_null_optional_fields_scores_zero():
    offer = {
        "Company_name": "NullFieldsCorp",
        "Base_pay": None,
        "Bonus": None,
        "Health_coverage": None,
        "PTO_days": None,
        "Role": None,
        "Remote_policy": None,
    }
    response = client.post("/api/compare", json={"offers": [offer]})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["offer_count"] == 1
    assert body["results"][0]["Company_name"] == "NullFieldsCorp"
    assert body["results"][0]["score"] == 0
    assert body["results"][0]["score_float"] == 0.0


def test_offer_with_omitted_optional_fields_scores_zero():
    offer = {"Company_name": "MinimalCorp"}
    response = client.post("/api/compare", json={"offers": [offer]})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["offer_count"] == 1
    assert body["results"][0]["Company_name"] == "MinimalCorp"
    assert body["results"][0]["score"] == 0
    assert body["results"][0]["score_float"] == 0.0


def test_offer_with_extra_metadata_fields_ignored():
    offer = {
        **AMAZON_OFFER,
        "benefits_notes": "401k 4% match, commuter stipend",
        "growth_notes": "Clear L5->L6 promotion path",
    }
    response = client.post("/api/compare", json={"offers": [offer]})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["offer_count"] == 1
    assert body["results"][0]["Company_name"] == "Amazon"
    assert body["results"][0]["score"] == 68
    assert body["results"][0]["score_float"] == 67.5


@pytest.mark.parametrize(
    "invalid_offer",
    [
        # Missing Company_name
        {
            "Base_pay": 90000,
            "Bonus": 5000,
            "Health_coverage": True,
            "PTO_days": 20,
            "Role": "full",
            "Remote_policy": "hybrid",
        },
        # Empty Company_name
        {**AMAZON_OFFER, "Company_name": ""},
        # Whitespace-only Company_name
        {**AMAZON_OFFER, "Company_name": "   "},
        # Negative Base_pay
        {**AMAZON_OFFER, "Base_pay": -1000},
        # Negative Bonus
        {**AMAZON_OFFER, "Bonus": -500},
        # Negative PTO_days
        {**AMAZON_OFFER, "PTO_days": -3},
        # Invalid Role
        {**AMAZON_OFFER, "Role": "intern"},
        # Invalid Remote_policy
        {**AMAZON_OFFER, "Remote_policy": "telecommute"},
        # Bad numeric type for Base_pay
        {**AMAZON_OFFER, "Base_pay": "ninety thousand"},
        # Bad boolean type for Health_coverage
        {**AMAZON_OFFER, "Health_coverage": "yes"},
    ],
)
def test_invalid_offer_fields_rejected(invalid_offer):
    response = client.post("/api/compare", json={"offers": [invalid_offer]})
    _assert_error_response(response, "INVALID_OFFER")


# ---------------------------------------------------------------------------
# 11. CORS Preflight & Header Verification
# ---------------------------------------------------------------------------


def test_cors_preflight_and_response_headers():
    origin = "http://localhost:3000"

    preflight = client.options(
        "/api/compare",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert preflight.status_code in (200, 204)
    assert "access-control-allow-origin" in preflight.headers
    assert preflight.headers["access-control-allow-origin"] in ("*", origin)

    post_resp = client.post(
        "/api/compare",
        json={"offers": [AMAZON_OFFER]},
        headers={"Origin": origin},
    )
    assert post_resp.status_code == 200
    assert "access-control-allow-origin" in post_resp.headers
    assert post_resp.headers["access-control-allow-origin"] in ("*", origin)
