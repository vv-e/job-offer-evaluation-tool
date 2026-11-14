#Author: Yusuf Mekias

import argparse
import json
from pathlib import Path

from Offer import Offer


#mapping required fields and their nonempty value types.
_FIELD_TYPES = {
    "Company_name": str,
    "Base_pay": int,
    "Bonus": int,
    "Health_coverage": bool,
    "PTO_days": int,
    "Role": str,
    "Remote_policy": str,
}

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

"""
Read a .json file, validate its fields, and return one Offer.
Invalid content --> ValueError. File access failures --> OSError.
"""
def load_offer(filename: str | Path) -> Offer:
    
    path = Path(filename)
    if path.suffix.lower() != ".json":
        raise ValueError("Input file must have a .json extension.")
    
    #load data
    with path.open("r", encoding="utf-8") as file:
        data = json.load(file, object_pairs_hook=_unique_fields)

    if not isinstance(data, dict):
        raise ValueError("Input must contain exactly one job offer as a JSON object.")

    #empty fields must be present.  unexpected fields are not accepted.
    missing = set(_FIELD_TYPES) - set(data)
    extra = set(data) - set(_FIELD_TYPES)
    if missing:
        raise ValueError(f"Missing required fields: {', '.join(sorted(missing))}")
    if extra:
        raise ValueError(f"Unexpected fields: {', '.join(sorted(extra))}")

    for name, expected_type in _FIELD_TYPES.items():
        value = data[name]

        if value is None or value == "":
            data[name] = None
            continue

        if type(value) is not expected_type:
            raise ValueError(f"{name} must be {expected_type.__name__}, null, or an empty string.")

        if expected_type is int and value < 0:
            raise ValueError(f"{name} must be a non-negative integer.")

    for name, allowed_values in _ALLOWED_VALUES.items():
        if data[name] is not None and data[name] not in allowed_values:
            raise ValueError(f"{name} must be one of: {', '.join(allowed_values)}.")

    # All the previous code was input validation.  If we got this far, we can use the auto load feature to create the Offer Object
    return Offer(**data)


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
