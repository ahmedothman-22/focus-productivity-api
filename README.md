# Student Productivity Prediction API

A student productivity prediction model developed and evaluated in a Jupyter Notebook, then integrated into a **FastAPI** service and deployed on **Vercel** as a REST API.

The API accepts five input features and returns an estimated productivity score on a scale of **0–100**.

## Live API Documentation

The deployed API is available on Vercel:

[Open API Documentation](https://focus-productivity-api.vercel.app/docs)

**Note:** The Swagger UI may require API key authorization before testing the `/predict` endpoint. Click **Authorize** and provide a valid API key.

The `/health` endpoint does not require authentication.

## Project Structure

```text
app/
  main.py            FastAPI application and endpoint definitions
  security.py        Optional API key protection
  model_service.py   Model loading and prediction logic
  schemas.py         Request and response validation
  transformers.py    Feature transformation logic

models/
  productivity_linear_model.joblib

tests/
  test_api_parity.py
  test_auth.py
  conftest.py
  fixtures/
    notebook_golden_cases.json

notebook/
  export_golden_cell.py

index.py                         Vercel entry point
.github/workflows/tests.yml      GitHub Actions workflow
vercel.json                      Vercel configuration
requirements.txt                 Runtime dependencies
requirements-dev.txt             Development dependencies
.python-version                  Python version
```

## Run Locally

### 1. Create a Virtual Environment

```bash
python -m venv .venv
```

### 2. Activate the Environment

**Windows (PowerShell):**

```powershell
.venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```bash
pip install -r requirements-dev.txt
```

### 4. Start the API

```bash
uvicorn app.main:app --reload --port 8000
```

The API will be available at:

- **API:** `http://localhost:8000`
- **Interactive API Documentation:** `http://localhost:8000/docs`

## API Endpoints

### `POST /predict`

Predicts a student's productivity score.

**Request Body**

All five fields are required. Additional fields are rejected.

| Field | Type | Valid Range |
|---|---|---|
| `sleep_hours` | Number | 0–24 |
| `study_hours_per_day` | Number | 0–24 |
| `stress_level` | Integer | 1–5 |
| `phone_usage_hours` | Number | 0–24 |
| `focus_level_1_5` | Integer | 1–5 |

**Example Request**

```bash
curl -X POST http://localhost:8000/predict \
  -H "Content-Type: application/json" \
  -d '{"sleep_hours":8,"study_hours_per_day":6,"stress_level":3,"phone_usage_hours":2,"focus_level_1_5":5}'
```

**Example Response**

```json
{
  "productivity_score": 77
}
```

**Status Codes**

| Code | Description |
|---|---|
| `200` | Prediction successful |
| `401` | Invalid or missing API key |
| `422` | Input validation error |
| `503` | Model not loaded |

### `GET /health`

Checks the API and model availability.

- `200`: Model is loaded and ready.
- `503`: Model is unavailable or the service is degraded.

This endpoint does not require authentication.

## API Key Protection

API key protection is **disabled by default** during local development.

To enable it, set the `API_KEY` environment variable.

For Vercel deployment, add `API_KEY` under:

**Vercel Project Settings → Environment Variables**

Redeploy the project after adding the variable.

When API key protection is enabled, the `/predict` endpoint requires the following header:

```text
X-API-Key: your-api-key
```

## Tests

Run the test suite using:

```bash
pytest -q
```

The tests cover:

- Prediction parity against notebook golden cases.
- Input validation.
- API key authentication.

Golden test cases are stored in:

```text
tests/fixtures/notebook_golden_cases.json
```

GitHub Actions automatically runs the tests on every push and pull request.

## Deploy to Vercel

1. Push the repository to GitHub.
2. Import the repository into [Vercel](https://vercel.com/), or deploy using the Vercel CLI:

   ```bash
   npx vercel --prod
   ```

3. Vercel automatically detects `index.py` as the application entry point.
4. Optionally, configure `API_KEY` in Vercel Environment Variables.
5. Redeploy if environment variables were changed.
6. Verify the deployment using:
   - `GET /health`
   - `POST /predict`

Use your production deployment URL when testing the endpoints.
