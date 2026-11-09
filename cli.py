# cli.py
import argparse
import json
from typing import Dict, Any

def format_score(offer: Dict[str, Any], score: float) -> None:
    """Pretty-print the single offer score to the terminal."""
    company = offer.get("company", "Unknown Company")
    role = offer.get("role", "Unknown Role")
    
    print("\n" + "=" * 50)
    print(" JOB OFFER SCORE")
    print("=" * 50)
    print(f"Company : {company}")
    print(f"Role    : {role}")
    print("-" * 50)
    print(f"Final Weighted Score: {score:.2f} / 100")
    print("=" * 50 + "\n")

def load_offer(path: str) -> Dict[str, Any]:
    """Load a single offer from a JSON file."""
    with open(path, "r") as f:
        return json.load(f)

def main():
    parser = argparse.ArgumentParser(description="Local job offer scorer")
    parser.add_argument("--json", type=str, help="Path to offer JSON file")
    parser.add_argument("--score", type=float, help="Pre-calculated score (for testing formatter)")
    args = parser.parse_args()

    # For your PR you can hard-code or accept a score
    if args.score is not None:
        # Demo path: just show the formatter
        sample_offer = {
            "company": "Acme Corp",
            "role": "Software Engineer"
        }
        format_score(sample_offer, args.score)
        return

    if args.json:
        offer = load_offer(args.json)
        # Placeholder — replace with real scoring function later
        fake_score = 85.0
        format_score(offer, fake_score)
    else:
        print("Provide --json path/to/offer.json or --score 85.5 for a quick demo")

if __name__ == "__main__":
    main()