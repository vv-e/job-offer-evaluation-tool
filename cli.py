# cli.py
import argparse
import json
from pathlib import Path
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
    parser = argparse.ArgumentParser(description="Local job offer tool")
    parser.add_argument("--json", type=str, help="Path to offer JSON file")
    parser.add_argument("--score", type=float, help="Pre-calculated score (for testing formatter)")
    parser.add_argument("--web", action="store_true", help="Open a local server to enter and compare offers")
    parser.add_argument("--port", type=int, default=8000, help="Local web server port (default 8000)")
    parser.add_argument("--store", type=Path, help="JSON file for the web app's saved offers")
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
        print("Run with --web to manage offers, or use --json path/to/offer.json or --score 85.5 for a scoring demo.")

if __name__ == "__main__":
    main()
