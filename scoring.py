# Author: John-Peter Bruner
# Ticket: BTS-17 - Implement core weighted scoring calculation function

from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Union

# Default priority weights 
DEFAULT_WEIGHTS: Dict[str, float] = {
    "Base_pay": 40.0,
    "Bonus": 15.0,
    "Health_coverage": 15.0,
    "PTO_days": 10.0,
    "Role": 10.0,
    "Remote_policy": 10.0,
}

# Normalization benchmarks 
DEFAULT_BENCHMARKS: Dict[str, Any] = {
    "Base_pay": 150000,   # $150,000+ base pay normalizes to 1.0
    "Bonus": 25000,       # $25,000+ bonus normalizes to 1.0
    "PTO_days": 25,       # 25+ PTO days normalizes to 1.0
    "Role": {
        "full": 1.0,
        "part": 0.5,
    },
    "Remote_policy": {
        "remote": 1.0,
        "hybrid": 0.75,
        "onsite": 0.4,
    },
}


def _extract_offer_dict(offer: Union[Dict[str, Any], Any]) -> Dict[str, Any]:
    """
    Convert an Offer dataclass instance or dictionary into a standard dictionary.
    Supports both Yusuf's Offer dataclass (Offer.py) and raw JSON dicts (cli.py).
    """
    if is_dataclass(offer) and not isinstance(offer, type):
        return asdict(offer)
    if isinstance(offer, dict):
        return dict(offer)
    if hasattr(offer, "__dict__"):
        return vars(offer)
    raise TypeError("Offer must be an Offer dataclass instance or a dictionary.")


def normalize_offer(
    offer: Union[Dict[str, Any], Any],
    benchmarks: Optional[Dict[str, Any]] = None,
) -> Dict[str, float]:
    """
    Normalize raw job offer attributes onto a 0.0 to 1.0 scale.
    None or missing values safely evaluate to 0.0.
    """
    data = _extract_offer_dict(offer)
    bench = benchmarks or DEFAULT_BENCHMARKS

    # 1. Base_pay (numeric, clamped between 0.0 and 1.0)
    base_pay = data.get("Base_pay")
    if base_pay is None or base_pay == "":
        norm_base = 0.0
    else:
        target_base = bench["Base_pay"]
        norm_base = min(max(float(base_pay) / target_base, 0.0), 1.0) if target_base > 0 else 0.0

    # 2. Bonus (numeric, clamped between 0.0 and 1.0)
    bonus = data.get("Bonus")
    if bonus is None or bonus == "":
        norm_bonus = 0.0
    else:
        target_bonus = bench["Bonus"]
        norm_bonus = min(max(float(bonus) / target_bonus, 0.0), 1.0) if target_bonus > 0 else 0.0

    # 3. Health_coverage (boolean -> 1.0 for True, 0.0 for False/None)
    health = data.get("Health_coverage")
    norm_health = 1.0 if health is True else 0.0

    # 4. PTO_days (numeric, clamped between 0.0 and 1.0)
    pto = data.get("PTO_days")
    if pto is None or pto == "":
        norm_pto = 0.0
    else:
        target_pto = bench["PTO_days"]
        norm_pto = min(max(float(pto) / target_pto, 0.0), 1.0) if target_pto > 0 else 0.0

    # 5. Role ("full" or "part")
    role = data.get("Role")
    role_map = bench["Role"]
    norm_role = float(role_map.get(str(role).lower(), 0.0)) if role else 0.0

    # 6. Remote_policy ("remote", "hybrid", or "onsite")
    remote = data.get("Remote_policy")
    remote_map = bench["Remote_policy"]
    norm_remote = float(remote_map.get(str(remote).lower(), 0.0)) if remote else 0.0

    return {
        "Base_pay": round(norm_base, 4),
        "Bonus": round(norm_bonus, 4),
        "Health_coverage": round(norm_health, 4),
        "PTO_days": round(norm_pto, 4),
        "Role": round(norm_role, 4),
        "Remote_policy": round(norm_remote, 4),
    }


def evaluate_offer_detailed(
    offer: Union[Dict[str, Any], Any],
    weights: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    Calculate the weighted score and return structured data for easy frontend/CLI consumption.
    Satisfies BTS-17 AC: 'Score data is structured for easy use by the frontend'.
    """
    data = _extract_offer_dict(offer)
    active_weights = weights if weights is not None else DEFAULT_WEIGHTS
    normalized = normalize_offer(data)

    total_weight = sum(active_weights.values())
    if total_weight <= 0:
        raise ValueError("Total priority weights must be greater than zero.")

    weighted_breakdown: Dict[str, float] = {}
    raw_weighted_sum = 0.0

    for field, norm_val in normalized.items():
        w = float(active_weights.get(field, 0.0))
        # Scale contribution out of 100
        contribution = norm_val * (w / total_weight) * 100.0
        weighted_breakdown[field] = round(contribution, 2)
        raw_weighted_sum += contribution

    final_score_float = round(raw_weighted_sum, 2)
    final_score_int = int(round(raw_weighted_sum))

    return {
        "Company_name": data.get("Company_name") or data.get("company") or "Unknown Company",
        "Role": data.get("Role") or data.get("role") or "Unknown Role",
        "score": final_score_int,
        "score_float": final_score_float,
        "normalized_values": normalized,
        "weighted_breakdown": weighted_breakdown,
        "weights_used": active_weights,
    }


def calculate_score(
    offer: Union[Dict[str, Any], Any],
    weights: Optional[Dict[str, float]] = None,
) -> int:
    """
    Core scoring function (BTS-17).
    Accepts an Offer object (from input_formatter.load_offer) or dict and optional priority weights.
    Returns a single integer score (0-100).
    """
    result = evaluate_offer_detailed(offer, weights)
    return result["score"]


# Alias for convenience in case teammates call score_offer()
score_offer = calculate_score


if __name__ == "__main__":
    # Try loading with Yusuf's input_formatter if present, otherwise fall back to json
    offer_path = Path("offer.json")
    if offer_path.exists():
        try:
            from input_formatter import load_offer
            loaded_offer = load_offer(offer_path)
        except ImportError:
            import json
            with offer_path.open("r", encoding="utf-8") as f:
                loaded_offer = json.load(f)

        details = evaluate_offer_detailed(loaded_offer)
        print(f"Company: {details['Company_name']}")
        print(f"Normalized Values: {details['normalized_values']}")
        print(f"Weighted Breakdown: {details['weighted_breakdown']}")
        print(f"Final Score (int): {details['score']} (exact: {details['score_float']})")