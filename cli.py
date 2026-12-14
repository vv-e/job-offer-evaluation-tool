# cli.py
import argparse
import json
from pathlib import Path
from Offer import Offer # teammate provided code
from scoring import calculate_score # teammate provided code

def format_score(offer: Offer, score: float) -> None:
    """Print single offer score to terminal temporarily."""
    company = offer.Company_name or "Unknown Company"
    role = offer.Role or "Unknown Role"
    base_pay = offer.Base_pay or 0
    bonus = offer.Bonus or 0
    health = "Yes" if offer.Health_coverage else "No"
    pto = offer.PTO_days or 0
    remote = offer.Remote_policy or "Unknown"

    print("\n" + "=" * 50)
    print(" JOB OFFER SCORE")
    print("=" * 50)
    print(f"Company      : {company}")
    print(f"Role         : {role}")
    print(f"Base Pay     : ${base_pay:,}")
    print(f"Bonus        : ${bonus:,}")
    print(f"Health Cov.  : {health}")
    print(f"PTO          : {pto} days/yr")
    print(f"Remote       : {remote}")
    print("-" * 50)
    print(f"Final Score  : {score:.2f} / 100")
    print("=" * 50 + "\n")

def main():
    parser = argparse.ArgumentParser(description="Local job offer scorer")
    parser.add_argument("--json", type=str, default="offer.json", help="Path to offer JSON file")
    parser.add_argument("--score", type=float, help="Override with a manual score (optional)")
    parser.add_argument("--web", action="store_true", help="Start the local offer library and ranking interface")
    parser.add_argument("--port", type=int, default=8000, help="Local web server port (default 8000)")
    parser.add_argument("--store", type=Path, help="JSON file for saved offers")
    args = parser.parse_args()

    if args.web:
        from web_app import DEFAULT_STORE, run_web

        if not 0 <= args.port <= 65535:
            parser.error("--port must be between 0 and 65535")
        try:
            run_web(args.port, args.store or DEFAULT_STORE)
        except OSError as error:
            parser.exit(1, f"Could not start the local app: {error}\n")
        return

    # Load offer
    with open(args.json, "r") as f:
        data = json.load(f)
    offer = Offer(**data)

    # Using our real scoring function
    if args.score is not None:
        score = args.score
    else:
        score = calculate_score(offer)

    format_score(offer, score)

if __name__ == "__main__":
    main()
