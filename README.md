# job-offer-evaluation-tool
A web app that helps users compare job offers by entering offer details, setting personal priority weights, and viewing a ranked side-by-side evaluation.

## Job Offer Evaluation Interface — BTS-10

This frontend lets users enter and compare job offers, adjust priority weights, and preview scores.

### Features

- Enter and compare up to 10 job offers.
- Adjust the six scoring weights: `Base_pay`, `Bonus`, `Health_coverage`, `PTO_days`, `Role`, and `Remote_policy`.
- Keep the total weight at 100% when a weight changes.
- Save the selected weights in the browser and display them as JSON.
- Preview scores locally using the sample scoring logic.

Equity and benefits package details appear in the comparison, but they are not included in the current score. Benefits are represented in the score as health coverage: offered or not offered.

### Run the frontend

From the project root, start the local web server:

```powershell
python -m http.server 5500 --directory frontend
```

Open this address in your browser:

```text
http://localhost:5500
```

### Test the weights

1. Add at least two offers.
2. Select **Preview with sample scores**.
3. Change a priority weight and check that the scores or ranking update.
4. Refresh the page and confirm the selected weights remain saved.
5. Select **Reset defaults** to restore the original weights.

### API comparison

The **Compare offers** button requires the BTS-21 backend API at `http://localhost:8000/api/compare`. The API is not included in this branch. Use **Preview with sample scores** to test the frontend without the backend.