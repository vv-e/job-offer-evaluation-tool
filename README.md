# job-offer-evaluation-tool
A web app that helps users compare job offers by entering offer details, setting personal priority weights, and viewing a ranked side-by-side evaluation.

## Run the local offer library

With Python 3.10 or newer, run `python3 cli.py --web` and open the local address it prints (by default `http://127.0.0.1:8000`). Use `--port` to choose another port.

Enter base salary, bonus, and equity value as whole-dollar amounts, and choose a remote policy. Zero is valid. You can also enter the company, employment type, health coverage, PTO, benefits notes, and growth notes. The library holds up to 10 offers. Reopen any saved offer to see its details, or select two or more to compare them side by side.

Offers persist in `~/.local/share/job-offer-evaluation-tool/offers.json`. To use a different file, run `python3 cli.py --web --store /path/to/offers.json`. The file contains an ordered JSON array using the field names from `offer.json`, plus `Equity_value`, `Benefits_notes`, and `Growth_notes`. A legacy single-offer file also opens and becomes a collection when you save another offer.

The comparison displays the values you entered. Weighting and ranking are separate sprint work. To run the tests, use `python3 -m unittest`.
