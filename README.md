# Job Offer Evaluation Tool

Save job offers locally, compare their details, and rank them using your priorities.

## Run the app

From the repository root with Python 3.10 or newer, run `python3 cli.py --web`. Open the address it prints (normally `http://127.0.0.1:8000`). Use `--port` to change the port or `--store /path/to/offers.json` to choose a different collection.

1. Enter base salary, bonus, and equity as whole-dollar amounts, then choose a remote policy. Zero is valid. Company name, employment type, health coverage, PTO, benefits notes, and growth notes are optional.
2. Save up to 10 offers. Reopen an offer to inspect it, or select two or more for a side-by-side comparison.
3. Open the weights and ranking view for your selection. Offers are ordered from the highest score to the lowest. Each score is a stacked bar split across base pay, bonus, health coverage, PTO, employment type, and remote policy. A wide window also shows the comparison table. A narrow window shows one ranked card per offer, with base pay, bonus, equity, and the total score. Adjust how much those six factors count toward the score. The weights total 100% and are saved in this browser. Equity and notes stay visible for comparison and do not change the score. Use **Reset defaults** to restore the original weights.

The default collection is `~/.local/share/job-offer-evaluation-tool/offers.json`. It uses the field names in `offer.json`, plus `Equity_value`, `Benefits_notes`, and `Growth_notes`. Opening a legacy single-offer file and saving another offer converts it to a collection.

## Score one JSON file

Run `python3 cli.py --json offer.json` to score the sample. With no arguments, the CLI uses `offer.json` in the current directory. The sample scores 68/100. To display a manual score for the same offer, add `--score 75`.

## Standalone frontend and API

The original weights frontend is also available on its own. Run `python3 -m http.server 5500 --directory frontend` and open `http://localhost:5500`. **Preview with sample scores** runs in the browser. **Compare offers** sends the offers and weights to the API on localhost port 8000. Browser data saved through this standalone frontend belongs to that browser origin.

To run the standalone FastAPI service, install `requirements.txt` into a virtual environment, then run `python -m uvicorn api:app --host 127.0.0.1 --port 8000`. If also running the integrated app, give it another port with `python3 cli.py --web --port 8001`. The API contract includes request and response examples. [API contract](API_CONTRACT.md)

## Tests

From an environment with `requirements.txt` installed, run `python -m pytest -q` for the scoring, API, and saved-offer tests.
