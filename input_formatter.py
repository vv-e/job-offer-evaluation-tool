#Author: Yusuf Mekias

import argparse
import json
from pathlib import Path

from Offer import Offer


# The original single-offer format requires these keys, including empty ones.
_ORIGINAL_FIELD_TYPES = {
    "Company_name": str,
    "Base_pay": int,
    "Bonus": int,
    "Health_coverage": bool,
    "PTO_days": int,
    "Role": str,
    "Remote_policy": str,
}
_FIELD_TYPES = {
    **_ORIGINAL_FIELD_TYPES,
    "Equity_value": int,
    "Benefits_notes": str,
    "Growth_notes": str,
}
_REQUIRED_ENTRY_FIELDS = ("Base_pay", "Bonus", "Equity_value", "Remote_policy")

#values are case-sensitive so the scoring code receives consistent terms.
_ALLOWED_VALUES = {
    "Role": ("full", "part"),
    "Remote_policy": ("remote", "hybrid", "onsite"),
}


def _unique_fields(pairs: list) -> dict:
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError(f"Duplicate field: {name}")
        result[name] = value
    return result


def read_offer_json(path: Path):
    """Read JSON without silently dropping duplicate fields."""
    with path.open("r", encoding="utf-8") as file:
        return json.load(file, object_pairs_hook=_unique_fields)


def validate_offer(data: dict, *, for_save: bool = False) -> Offer:
    """Validate an existing offer, or enforce the required values for a new entry."""
    if not isinstance(data, dict):
        raise ValueError("Input must contain exactly one job offer as a JSON object.")

    if for_save:
        missing = [name for name in _REQUIRED_ENTRY_FIELDS if data.get(name) in (None, "")]
    else:
        missing = _ORIGINAL_FIELD_TYPES.keys() - data.keys()
    extra = data.keys() - _FIELD_TYPES.keys()
    if missing:
        raise ValueError(f"Missing required fields: {', '.join(sorted(missing))}")
    if extra:
        raise ValueError(f"Unexpected fields: {', '.join(sorted(extra))}")

    values = {}
    for name, expected_type in _FIELD_TYPES.items():
        value = data.get(name)

        if value is None or value == "":
            values[name] = None
            continue

        if type(value) is not expected_type:
            raise ValueError(f"{name} must be {expected_type.__name__}, null, or an empty string.")

        if expected_type is int and value < 0:
            raise ValueError(f"{name} must be a non-negative integer.")
        values[name] = value

    for name, allowed_values in _ALLOWED_VALUES.items():
        if values[name] is not None and values[name] not in allowed_values:
            raise ValueError(f"{name} must be one of: {', '.join(allowed_values)}.")

    return Offer(**values)


def load_offer(filename: str | Path) -> Offer:
    """Load one offer, including offers saved before equity and notes were added."""
    path = Path(filename)
    if path.suffix.lower() != ".json":
        raise ValueError("Input file must have a .json extension.")
    return validate_offer(read_offer_json(path))


def main() -> None:
    #load .json file with argparse
    parser = argparse.ArgumentParser(description="Validate a single job offer JSON file.")
    parser.add_argument("filename", help="Path to the job offer .json file")
    args = parser.parse_args()
    #attempt to load file.  If something is not right, will throw either OSError or ValueError
    try:
        load_offer(args.filename)
    except (OSError, ValueError) as error:
        # cli errors go to stderr and return a nonzero exit code.
        parser.exit(status=1, message=f"Error: {error}\n")

    print("Offer loaded successfully")


if __name__ == "__main__":
    main()
