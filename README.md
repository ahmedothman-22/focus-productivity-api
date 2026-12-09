تقدر تنسخ النسخة المنسقة دي مباشرة في `ai/focus-productivity-api/README.md`:

```markdown
# Student Productivity Prediction API

FastAPI service serving a pre-trained **Linear Regression** pipeline (`scikit-learn`) to predict a student's productivity score (`0–100`). Ready for Vercel deployment.

## Run Locally

```bash
python -m venv .venv
.venv\Scripts\Activate.ps1      # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000

```

Interactive docs: `http://localhost:8000/docs`

## Endpoints

### `POST /predict`

Returns `{"productivity_score": <int 0-100>}`. All 5 fields are required (extra fields are rejected):

| Field | Type | Range |
| --- | --- | --- |
| `sleep_hours` | number | 0–24 |
| `study_hours_per_day` | number | 0–24 |
| `stress_level` | integer | 1–5 |
| `phone_usage_hours` | number | 0–24 |
| `focus_level_1_5` | integer | 1–5 |

**Example:**

```bash
curl -X POST http://localhost:8000/predict \
  -H "Content-Type: application/json" \
  -d '{"sleep_hours":8,"study_hours_per_day":6,"stress_level":3,"phone_usage_hours":2,"focus_level_1_5":5}'
# {"productivity_score": 77}

```

**Status codes:** `200` OK · `401` Invalid/missing API key · `422` Validation error · `503` Model not loaded.

### `GET /health`

Always open (no auth required). Returns `200` when the model is loaded, or `503` if degraded.

## Optional API Key Protection

Protection is off by default locally. To enable it, set the `API_KEY` environment variable (locally or in **Vercel Project Settings → Environment Variables** and redeploy).

When set, `/predict` requires the header:

```text
X-API-Key: <your-key>

```

## Tests

```bash
pytest -q

```

Tests verify API parity against notebook golden cases (`tests/fixtures/notebook_golden_cases.json`), input validation, and API key auth. GitHub Actions runs them automatically on every push/PR.

## Deploy to Vercel

1. Push the repo to GitHub and import it in Vercel (or run `npx vercel --prod`).
2. Vercel automatically detects `index.py` as the entrypoint.
3. (Optional) Add `API_KEY` in Vercel Environment Variables and redeploy.
4. Verify with `GET /health` and `POST /predict` on your production URL.

```

```
