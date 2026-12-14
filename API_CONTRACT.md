# Job Offer Evaluation Tool — API Contract & Handoff Guide

> **Jira Ticket:** `BTS-21` (Backend Web/API Bridge & Weight Validation)  
> **Branch:** `bts-21-api-bridge`  
> **Unblocks:** `BTS-9` (Offer Entry), `BTS-10` (Priority Weights), `BTS-22` (Ranked Comparison & Visualization)

This document is the single source of truth for the HTTP API bridging the Python scoring engine (`scoring.py` / `Offer.py`) to the web front end. Teammates working on **BTS-9**, **BTS-10**, and **BTS-22** can build and test against this contract in parallel without ambiguity.

---

## 1. Overview & Ticket Mapping

| Item | Value |
| --- | --- |
| **Base URL** | `http://localhost:8000` |
| **Primary Endpoint** | `POST http://localhost:8000/api/compare` |
| **Health Check** | `GET http://localhost:8000/health` → `200 OK` (`{"status": "ok"}`) |
| **Interactive Docs (Swagger UI)** | `http://localhost:8000/docs` |
| **Content-Type** | `application/json` (request and response) |
| **CORS** | Enabled for all local front-end origins (`*`), all methods, all headers |
| **Performance SLA** | `< 2 seconds` end-to-end for up to 10 offers (PRD/SDD NFR #1, BTS-21 & BTS-22 AC) |

### Teammate Handoff Summary

- **BTS-9 (Yusuf — Offer Entry Form, up to 10 offers):** Send `offers` as an array of `1` to `10` offer objects matching `Offer.py`. Only `Company_name` is required; omitted, `null`, or `""` optional fields safely score as `0.0`. Extra UI-only fields stored in client state (e.g., `benefits_notes`, `growth_notes`, `equity`) are safely ignored by `/api/compare`.
- **BTS-10 (Mahmoud — Priority Weight Sliders summing to 100%):** Send `weights` using the exact 6 case-sensitive keys from `scoring.py`. Values must be non-negative (`>= 0`) and sum to `100.0` (tolerance `±0.01`). Omitting `weights` (or passing `null`) uses the default weights.
- **BTS-22 (Will — Ranked Bar Chart, Comparison Table & Mobile View, `<2s` render):** Consume `results` directly—it is pre-sorted highest-to-lowest by `score_float` with 1-based `rank`, integer `score` (`0–100`), exact `score_float`, per-category weighted point contributions (`category_breakdown`), and `0.0–1.0` normalized metrics (`normalized_values`).

---

## 2. Endpoints

### 2.1 Health Check — `GET /health`

Verifies that the local API server is running and reachable from the browser.

**Response (`200 OK`):**

```json
{
  "status": "ok"
}
```

---

### 2.2 Compare & Rank Offers — `POST /api/compare`

Validates the offer list and optional priority weights, evaluates each offer through `scoring.py`, and returns the ranked results sorted from highest score to lowest score.

#### Top-Level Request Body

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `offers` | `Array<Offer>` | **Yes** | Non-empty array of `1` to `10` job offer objects. |
| `weights` | `Object \| null` | No | Optional map of priority weights summing to `100.0`. When omitted or `null`, default weights are used. |

---

#### Offer Object Schema (`offers[i]`)

Field names match the `Offer` dataclass in `Offer.py` (case-sensitive):

| Field | JSON Type | Required | Allowed Values / Constraints | Normalization Benchmark (`scoring.py`) |
| --- | --- | --- | --- | --- |
| `Company_name` | `string` | **Yes** | Non-empty string (whitespace-only is rejected). | Display label only (not scored). |
| `Base_pay` | `integer \| null` | No | Non-negative integer (`>= 0`). | Linear `0.0–1.0`, capped at `$150,000+` → `1.0`. |
| `Bonus` | `integer \| null` | No | Non-negative integer (`>= 0`). | Linear `0.0–1.0`, capped at `$25,000+` → `1.0`. |
| `Health_coverage` | `boolean \| null` | No | `true`, `false`, or `null`. | `true` → `1.0`; `false` or `null` → `0.0`. |
| `PTO_days` | `integer \| null` | No | Non-negative integer (`>= 0`). | Linear `0.0–1.0`, capped at `25+` days → `1.0`. |
| `Role` | `string \| null` | No | `"full"`, `"part"`, or `null` (case-insensitive). | `"full"` → `1.0`; `"part"` → `0.5`; missing/other → `0.0`. |
| `Remote_policy` | `string \| null` | No | `"remote"`, `"hybrid"`, `"onsite"`, or `null` (case-insensitive). | `"remote"` → `1.0`; `"hybrid"` → `0.75`; `"onsite"` → `0.4`; missing/other → `0.0`. |

> **Notes for BTS-9 (Offer Entry):**
> - **Empty optional inputs:** Passing `null`, omitting a field, or sending an empty string `""` for optional fields safely evaluates to `0.0` in `scoring.py`. Note that `0` and `false` remain meaningful values (`0` dollars / `false` coverage).
> - **Extra UI-only fields:** Client-side fields not yet in `Offer.py`/`scoring.py` (such as `benefits_notes`, `growth_notes`, `equity`, `location`, or client-side `id`) are **safely ignored** by `POST /api/compare` rather than causing a rejection.
> - **Offer count limits:** Fewer than `1` offer returns HTTP `400` (`EMPTY_OFFERS`); more than `10` offers returns HTTP `400` (`TOO_MANY_OFFERS`).

---

#### Weights Object Schema (`weights`)

Keys are **case-sensitive** and must match `scoring.py`:

| Weight Key | Type | Default Weight |
| --- | --- | --- |
| `Base_pay` | `number` (`>= 0`) | `40.0` |
| `Bonus` | `number` (`>= 0`) | `15.0` |
| `Health_coverage` | `number` (`>= 0`) | `15.0` |
| `PTO_days` | `number` (`>= 0`) | `10.0` |
| `Role` | `number` (`>= 0`) | `10.0` |
| `Remote_policy` | `number` (`>= 0`) | `10.0` |
| **Total** | | **`100.0`** |

> **Validation Rules Enforced for BTS-10 (Priority Weights):**
> 1. **Omitted or `null`:** Uses `DEFAULT_WEIGHTS` above (`40 / 15 / 15 / 10 / 10 / 10`).
> 2. **Strict key allowlist:** Only the 6 keys listed above are accepted. Any unknown or misspelled key (e.g., `"base_pay"` or `"Equity"`) returns HTTP `400` (`INVALID_WEIGHT_KEYS`).
> 3. **Numeric values only:** Non-numeric values (including booleans, strings, `NaN`, or `null` inside the `weights` map) return HTTP `400` (`INVALID_WEIGHT_VALUE`).
> 4. **Non-negative values:** Every weight must be `>= 0`. Any negative value returns HTTP `400` (`NEGATIVE_WEIGHT`).
> 5. **Sum to 100%:** All provided weights must sum to `100.0` within a floating-point tolerance of `±0.01` (`99.99 <= sum <= 100.01`). Otherwise, returns HTTP `400` (`INVALID_WEIGHT_SUM`).
> 6. **Partial subsets allowed:** Sending a subset of valid keys whose values sum to `100.0` (e.g., `{"Base_pay": 70, "Remote_policy": 30}`) is valid—omitted valid keys automatically default to `0.0` and appear as `0.0` in `weights_used`.

---

## 3. Success Response Schema (`200 OK`)

`POST /api/compare` returns a JSON object with this exact shape:

| Field | Type | Description |
| --- | --- | --- |
| `offer_count` | `integer` | Number of evaluated offers (`1–10`). |
| `weights_used` | `Object<string, number>` | All 6 weight keys as floats summing to `100.0` (reflects defaults or validated custom weights, with omitted subset keys filled as `0.0`). |
| `results` | `Array<RankedOfferResult>` | Evaluated offers sorted **highest-to-lowest** by `score_float`. |

#### `RankedOfferResult` Item (`results[i]`)

| Field | Type | Description |
| --- | --- | --- |
| `rank` | `integer` | 1-based rank (`1` through `offer_count`). |
| `Company_name` | `string` | Company name from the input offer. |
| `Role` | `string` | Role from the input offer, or `"Unknown Role"` when omitted/`null`/empty. |
| `score` | `integer` | Overall score (`0–100`), rounded integer (`int(round(raw_weighted_sum))`). |
| `score_float` | `number` | Exact overall score (`0.0–100.0`), rounded to 2 decimal places. |
| `category_breakdown` | `Object<string, number>` | Weighted point contribution (out of `100`) for each of the 6 categories, rounded to 2 decimal places. Sum equals `score_float` (within rounding). |
| `normalized_values` | `Object<string, number>` | Normalized `0.0–1.0` value for each of the 6 categories, rounded to 4 decimal places. |

> **Formula Reference (`scoring.py`):**
> - Each category's weighted contribution is `normalized_value * (weight / 100.0) * 100.0 = normalized_value * weight`.
> - **Tip for BTS-22 (Charts & Comparison UI):**
>   - Use `results[i].score` for headline score badges (`0–100`) and `results[i].score_float` for precise tooltips or tie-breaking.
>   - Use `results[i].category_breakdown` directly to render stacked horizontal/vertical bar segments whose total length equals `score_float`.
>   - Use `results[i].normalized_values` (`0.0–1.0`) for per-criterion progress bars or raw attribute comparisons.

---

## 4. Error Response Schema (`400 Bad Request`)

All validation errors return HTTP `400 Bad Request` with a consistent JSON envelope so the front end can render inline banners or field-level messages reliably:

```json
{
  "error": "<ERROR_CODE>",
  "message": "<Human-readable error description>",
  "details": {}
}
```

| Field | Type | Description |
| --- | --- | --- |
| `error` | `string` | Machine-readable error code (see table below). |
| `message` | `string` | Clear, user-displayable explanation of what failed. |
| `details` | `object` | Structured context (e.g., offending keys, offer index, actual sum) for UI highlighting. |

### Error Codes Reference

| Error Code | HTTP Status | Trigger Condition | Typical `details` Keys |
| --- | --- | --- | --- |
| `EMPTY_OFFERS` | `400` | `offers` is empty (`[]`). | `received`, `min_allowed` |
| `TOO_MANY_OFFERS` | `400` | `offers` contains more than `10` items. | `received`, `max_allowed` |
| `INVALID_WEIGHT_KEYS` | `400` | `weights` contains one or more unrecognized keys. | `unknown_keys`, `allowed_keys` |
| `INVALID_WEIGHT_VALUE` | `400` | A weight value is not a finite number (e.g., string, boolean, `null`, `NaN`). | `invalid_keys` |
| `NEGATIVE_WEIGHT` | `400` | One or more weight values are `< 0`. | `negative_keys` |
| `INVALID_WEIGHT_SUM` | `400` | Sum of weights is outside `100.0 ± 0.01`. | `sum`, `expected` |
| `INVALID_OFFER` | `400` | An offer is missing a non-empty `Company_name`, has negative `Base_pay`/`Bonus`/`PTO_days`, or has an invalid `Role`/`Remote_policy` value. | `index`, `field`, `received` (and `allowed_values` for enums) |
| `VALIDATION_ERROR` | `400` | Malformed JSON body, missing `offers`, wrong top-level field type (e.g., `offers` is not a list or `weights` is not an object), or general request schema violation. | `field`, `received_type`, `reason`, or `errors` |

---

## 5. Copy-Paste Sample Requests & Responses

All numbers below are verified directly against `scoring.py`.

### Sample 1A: Multi-Offer Request with Default Weights

Omit `weights` (or set `"weights": null`) to score using `DEFAULT_WEIGHTS`. Includes the `Amazon` offer from `offer.json` (`score: 68`, `score_float: 67.5`) alongside `Stripe` (`score: 93`, `score_float: 93.0`).

**Request (`POST /api/compare`):**

```json
{
  "offers": [
    {
      "Company_name": "Amazon",
      "Base_pay": 90000,
      "Bonus": 5000,
      "Health_coverage": true,
      "PTO_days": 20,
      "Role": "full",
      "Remote_policy": "hybrid"
    },
    {
      "Company_name": "Stripe",
      "Base_pay": 135000,
      "Bonus": 20000,
      "Health_coverage": true,
      "PTO_days": 25,
      "Role": "full",
      "Remote_policy": "remote"
    }
  ]
}
```

**Response (`200 OK`):**

```json
{
  "offer_count": 2,
  "weights_used": {
    "Base_pay": 40.0,
    "Bonus": 15.0,
    "Health_coverage": 15.0,
    "PTO_days": 10.0,
    "Role": 10.0,
    "Remote_policy": 10.0
  },
  "results": [
    {
      "rank": 1,
      "Company_name": "Stripe",
      "Role": "full",
      "score": 93,
      "score_float": 93.0,
      "category_breakdown": {
        "Base_pay": 36.0,
        "Bonus": 12.0,
        "Health_coverage": 15.0,
        "PTO_days": 10.0,
        "Role": 10.0,
        "Remote_policy": 10.0
      },
      "normalized_values": {
        "Base_pay": 0.9,
        "Bonus": 0.8,
        "Health_coverage": 1.0,
        "PTO_days": 1.0,
        "Role": 1.0,
        "Remote_policy": 1.0
      }
    },
    {
      "rank": 2,
      "Company_name": "Amazon",
      "Role": "full",
      "score": 68,
      "score_float": 67.5,
      "category_breakdown": {
        "Base_pay": 24.0,
        "Bonus": 3.0,
        "Health_coverage": 15.0,
        "PTO_days": 8.0,
        "Role": 10.0,
        "Remote_policy": 7.5
      },
      "normalized_values": {
        "Base_pay": 0.6,
        "Bonus": 0.2,
        "Health_coverage": 1.0,
        "PTO_days": 0.8,
        "Role": 1.0,
        "Remote_policy": 0.75
      }
    }
  ]
}
```

---

### Sample 1B: Multi-Offer Request with Custom Weights

Same two offers, but with user-adjusted sliders prioritizing `Remote_policy` (`25%`) and `PTO_days` (`20%`). Notice how the scores and `category_breakdown` dynamically recalculate.

**Request (`POST /api/compare`):**

```json
{
  "offers": [
    {
      "Company_name": "Amazon",
      "Base_pay": 90000,
      "Bonus": 5000,
      "Health_coverage": true,
      "PTO_days": 20,
      "Role": "full",
      "Remote_policy": "hybrid"
    },
    {
      "Company_name": "Stripe",
      "Base_pay": 135000,
      "Bonus": 20000,
      "Health_coverage": true,
      "PTO_days": 25,
      "Role": "full",
      "Remote_policy": "remote"
    }
  ],
  "weights": {
    "Base_pay": 30.0,
    "Bonus": 10.0,
    "Health_coverage": 10.0,
    "PTO_days": 20.0,
    "Role": 5.0,
    "Remote_policy": 25.0
  }
}
```

**Response (`200 OK`):**

```json
{
  "offer_count": 2,
  "weights_used": {
    "Base_pay": 30.0,
    "Bonus": 10.0,
    "Health_coverage": 10.0,
    "PTO_days": 20.0,
    "Role": 5.0,
    "Remote_policy": 25.0
  },
  "results": [
    {
      "rank": 1,
      "Company_name": "Stripe",
      "Role": "full",
      "score": 95,
      "score_float": 95.0,
      "category_breakdown": {
        "Base_pay": 27.0,
        "Bonus": 8.0,
        "Health_coverage": 10.0,
        "PTO_days": 20.0,
        "Role": 5.0,
        "Remote_policy": 25.0
      },
      "normalized_values": {
        "Base_pay": 0.9,
        "Bonus": 0.8,
        "Health_coverage": 1.0,
        "PTO_days": 1.0,
        "Role": 1.0,
        "Remote_policy": 1.0
      }
    },
    {
      "rank": 2,
      "Company_name": "Amazon",
      "Role": "full",
      "score": 70,
      "score_float": 69.75,
      "category_breakdown": {
        "Base_pay": 18.0,
        "Bonus": 2.0,
        "Health_coverage": 10.0,
        "PTO_days": 16.0,
        "Role": 5.0,
        "Remote_policy": 18.75
      },
      "normalized_values": {
        "Base_pay": 0.6,
        "Bonus": 0.2,
        "Health_coverage": 1.0,
        "PTO_days": 0.8,
        "Role": 1.0,
        "Remote_policy": 0.75
      }
    }
  ]
}
```

---

### Sample 2: Minimal Offer (Omitted / `null` Optional Fields & Ignored UI-Only Fields)

Demonstrates that only `Company_name` is required, `null`/omitted fields safely score as `0.0`, `Role` falls back to `"Unknown Role"`, and extra client-side fields (`equity`, `benefits_notes`, `growth_notes`) are ignored.

**Request (`POST /api/compare`):**

```json
{
  "offers": [
    {
      "Company_name": "Stealth Co",
      "Base_pay": null,
      "Bonus": null,
      "Health_coverage": null,
      "PTO_days": null,
      "Role": null,
      "Remote_policy": null,
      "equity": "0.5% over 4 years",
      "benefits_notes": "401k match TBD",
      "growth_notes": "Founding engineer track"
    }
  ]
}
```

**Response (`200 OK`):**

```json
{
  "offer_count": 1,
  "weights_used": {
    "Base_pay": 40.0,
    "Bonus": 15.0,
    "Health_coverage": 15.0,
    "PTO_days": 10.0,
    "Role": 10.0,
    "Remote_policy": 10.0
  },
  "results": [
    {
      "rank": 1,
      "Company_name": "Stealth Co",
      "Role": "Unknown Role",
      "score": 0,
      "score_float": 0.0,
      "category_breakdown": {
        "Base_pay": 0.0,
        "Bonus": 0.0,
        "Health_coverage": 0.0,
        "PTO_days": 0.0,
        "Role": 0.0,
        "Remote_policy": 0.0
      },
      "normalized_values": {
        "Base_pay": 0.0,
        "Bonus": 0.0,
        "Health_coverage": 0.0,
        "PTO_days": 0.0,
        "Role": 0.0,
        "Remote_policy": 0.0
      }
    }
  ]
}
```

---

### Sample 3: Error Responses (`400 Bad Request`)

#### `NEGATIVE_WEIGHT`

```json
{
  "error": "NEGATIVE_WEIGHT",
  "message": "Weight values cannot be negative.",
  "details": {
    "negative_keys": {
      "Bonus": -10.0
    }
  }
}
```

#### `INVALID_WEIGHT_KEYS`

```json
{
  "error": "INVALID_WEIGHT_KEYS",
  "message": "Unknown weight key(s): Equity.",
  "details": {
    "unknown_keys": ["Equity"],
    "allowed_keys": [
      "Base_pay",
      "Bonus",
      "Health_coverage",
      "PTO_days",
      "Role",
      "Remote_policy"
    ]
  }
}
```

#### `INVALID_WEIGHT_SUM`

```json
{
  "error": "INVALID_WEIGHT_SUM",
  "message": "Weights must sum to 100.0%, but received 85.0%.",
  "details": {
    "sum": 85.0,
    "expected": 100.0
  }
}
```

#### `TOO_MANY_OFFERS`

```json
{
  "error": "TOO_MANY_OFFERS",
  "message": "Too many offers provided (11). Maximum allowed is 10.",
  "details": {
    "received": 11,
    "max_allowed": 10
  }
}
```

#### `EMPTY_OFFERS`

```json
{
  "error": "EMPTY_OFFERS",
  "message": "At least one job offer is required for comparison.",
  "details": {
    "received": 0,
    "min_allowed": 1
  }
}
```

#### `INVALID_WEIGHT_VALUE`

```json
{
  "error": "INVALID_WEIGHT_VALUE",
  "message": "Weight values must be finite numbers (int or float, not boolean).",
  "details": {
    "invalid_keys": {
      "Base_pay": "forty"
    }
  }
}
```

#### `INVALID_OFFER`

```json
{
  "error": "INVALID_OFFER",
  "message": "Offer at index 0 must include a non-empty string 'Company_name'.",
  "details": {
    "index": 0,
    "field": "Company_name",
    "received": ""
  }
}
```

#### `VALIDATION_ERROR`

```json
{
  "error": "VALIDATION_ERROR",
  "message": "Field 'offers' must be a JSON list.",
  "details": {
    "field": "offers",
    "received_type": "dict"
  }
}
```

---

## 6. Quick Integration Snippets

### Browser `fetch()` (for BTS-9 / BTS-10 / BTS-22 Front End)

```javascript
async function compareOffers(offers, weights = null) {
  const payload = weights ? { offers, weights } : { offers };

  const response = await fetch("http://localhost:8000/api/compare", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  const data = await response.json();

  if (!response.ok) {
    // Consistent error envelope: { error, message, details }
    throw new Error(`[${data.error}] ${data.message}`);
  }

  return data; // { offer_count, weights_used, results: [...] }
}

// Example usage:
compareOffers(
  [
    {
      Company_name: "Amazon",
      Base_pay: 90000,
      Bonus: 5000,
      Health_coverage: true,
      PTO_days: 20,
      Role: "full",
      Remote_policy: "hybrid",
    },
    {
      Company_name: "Stripe",
      Base_pay: 135000,
      Bonus: 20000,
      Health_coverage: true,
      PTO_days: 25,
      Role: "full",
      Remote_policy: "remote",
    },
  ],
  {
    Base_pay: 30,
    Bonus: 10,
    Health_coverage: 10,
    PTO_days: 20,
    Role: 5,
    Remote_policy: 25,
  }
)
  .then((data) => console.log("Ranked results:", data.results))
  .catch((err) => console.error("Comparison error:", err.message));
```

### Windows PowerShell (`Invoke-RestMethod`)

```powershell
# Health check
Invoke-RestMethod -Uri "http://localhost:8000/health" -Method Get

# Compare offers
$body = @{
    offers = @(
        @{
            Company_name    = "Amazon"
            Base_pay        = 90000
            Bonus           = 5000
            Health_coverage = $true
            PTO_days        = 20
            Role            = "full"
            Remote_policy   = "hybrid"
        },
        @{
            Company_name    = "Stripe"
            Base_pay        = 135000
            Bonus           = 20000
            Health_coverage = $true
            PTO_days        = 25
            Role            = "full"
            Remote_policy   = "remote"
        }
    )
} | ConvertTo-Json -Depth 4

Invoke-RestMethod -Uri "http://localhost:8000/api/compare" -Method Post -ContentType "application/json" -Body $body | ConvertTo-Json -Depth 5
```

### `curl` (macOS / Linux / Git Bash)

```bash
# Health check
curl http://localhost:8000/health

# Compare offers
curl -X POST http://localhost:8000/api/compare \
  -H "Content-Type: application/json" \
  -d '{
    "offers": [
      {
        "Company_name": "Amazon",
        "Base_pay": 90000,
        "Bonus": 5000,
        "Health_coverage": true,
        "PTO_days": 20,
        "Role": "full",
        "Remote_policy": "hybrid"
      },
      {
        "Company_name": "Stripe",
        "Base_pay": 135000,
        "Bonus": 20000,
        "Health_coverage": true,
        "PTO_days": 25,
        "Role": "full",
        "Remote_policy": "remote"
      }
    ]
  }'
```

---

## 7. How to Run Locally

### 1. Create & Activate a Virtual Environment (`.venv`)

From the repository root (`job-offer-evaluation-tool`):

```bash
python -m venv .venv
```

Activate `.venv` for your shell:

- **Windows PowerShell:**
  ```powershell
  .\.venv\Scripts\Activate.ps1
  ```
  *(If PowerShell blocks script execution, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.)*
- **Windows Command Prompt (CMD):**
  ```cmd
  .\.venv\Scripts\activate.bat
  ```
- **macOS / Linux:**
  ```bash
  source .venv/bin/activate
  ```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Start the API Server

```bash
uvicorn api:app --reload --host 0.0.0.0 --port 8000
```

Once running:
- **API Base URL:** `http://localhost:8000`
- **Health Check:** `http://localhost:8000/health`
- **Interactive Swagger UI:** `http://localhost:8000/docs` (try requests directly in the browser)

### 4. Run Automated Tests

```bash
pytest
```

To run with verbose output:

```bash
pytest -v
```
