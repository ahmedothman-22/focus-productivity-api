# Student Productivity Prediction API (FastAPI + Vercel)

REST API that serves the final **Linear Regression** pipeline from
`adaptive-focus-productivity-assistant.ipynb`. The model is loaded from a `.joblib`
file - it is never retrained, and preprocessing (`cap_and_dampen_study` -> median imputer ->
`StandardScaler`) runs inside that same saved pipeline.

## Structure

```text
app/
  main.py            FastAPI app: GET /health, POST /predict, error handlers
  security.py        optional X-API-Key protection for /predict (env var API_KEY)
  model_service.py   loads the .joblib once (lazily) and predicts
  schemas.py         request/response validation (the 5 notebook features, nothing else)
  transformers.py    cap_and_dampen_study - same function as notebook cell 39
models/
  productivity_linear_model.joblib     <- exported by notebook cell 55
tests/
  test_api_parity.py                   API vs notebook numbers + validation
  test_auth.py                         API key protection, open /health, CORS preflight
  conftest.py                          every test starts with API_KEY unset
  fixtures/notebook_golden_cases.json  predictions produced by the notebook model
notebook/export_golden_cell.py         cell that (re)generates the golden fixture
index.py             Vercel entrypoint (exposes `app`)
.github/workflows/tests.yml            runs pytest on every push / pull request (Python 3.12)
vercel.json  requirements.txt  requirements-dev.txt  .python-version
```

## Run locally

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1          
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

Open http://localhost:8000/docs (interactive Swagger UI).

Locally the API key protection is **off** (no `API_KEY` set), so no header is needed. To try it:
`$env:API_KEY="my-local-key"` (PowerShell) or `export API_KEY=my-local-key` (macOS/Linux) before `uvicorn`.

```bash
curl http://localhost:8000/health
curl -X POST http://localhost:8000/predict -H "Content-Type: application/json" \
  -d '{"sleep_hours":8,"study_hours_per_day":6,"stress_level":3,"phone_usage_hours":2,"focus_level_1_5":5}'
# {"productivity_score":77}
```

## API contract

**POST /predict** - all five fields are required, extra fields are rejected. When `API_KEY` is configured on the server, the header `X-API-Key: <key>` is required too (see *API key protection* below).

| field | type | allowed |
|---|---|---|
| `sleep_hours` | number | 0-24 |
| `study_hours_per_day` | number | 0-24 |
| `stress_level` | integer | 1-5 (training scale: original 1-10 mapped with `ceil(x/2)`) |
| `phone_usage_hours` | number | 0-24 |
| `focus_level_1_5` | integer | 1-5 |

Numbers must be JSON numbers (`7.5`, not `"7.5"`; `true` is rejected). `3.0` is accepted for integer fields.

`200` -> `{"productivity_score": 77}` (raw model output clipped to [0, 100], rounded to an integer).

`422` (missing / wrong type / out of range / unknown field) lists every problem:
```json
{"detail": "Invalid or missing input features.",
 "errors": [{"field": "stress_level", "message": "Input should be less than or equal to 5", "type": "less_than_equal"}]}
```
`401` if `API_KEY` is configured on the server and the `X-API-Key` header is missing or wrong:
```json
{"detail": "Invalid or missing API key."}
```
(Authentication is checked before the body is validated, so a caller without a valid key never gets a 422.)

`503` if the model file is missing or cannot be loaded (also reported by `/health`).

**GET /health** (always open, no key needed) -> `200 {"status":"ok","model_loaded":true,"expected_features":[...],"message":"..."}` or `503 {"status":"degraded","model_loaded":false,...}`. The response does not include the server's model file path.

## API key protection

`POST /predict` can be protected with a shared API key. It is **opt-in through an environment variable**:

| `API_KEY` on the server | behaviour |
|---|---|
| not set, or empty | protection **off** - `/predict` works without any header (local runs, tests) |
| set to a value | `/predict` requires header `X-API-Key: <that value>`, otherwise `401` |

`GET /health`, `GET /`, `/docs` and CORS preflight (`OPTIONS`) never require the key.

**Set it on Vercel:** Project -> Settings -> Environment Variables -> add `API_KEY` with a long random value (for example `python -c "import secrets; print(secrets.token_urlsafe(32))"`) for the environments you use (Production, and Preview if you test there). Environment variable changes only apply to **new deployments**, so redeploy afterwards.

> Warning: if `API_KEY` is missing (typo in the name, wrong environment, not redeployed), the API silently runs **unprotected**. After deploying, check that a call *without* the header returns `401`.

**Call it with curl:**
```bash
curl -X POST https://<your-project>.vercel.app/predict \
  -H "Content-Type: application/json" -H "X-API-Key: <your-key>" \
  -d '{"sleep_hours":8,"study_hours_per_day":6,"stress_level":3,"phone_usage_hours":2,"focus_level_1_5":5}'
```
In Swagger UI (`/docs`) use the **Authorize** button and paste the key.

**Limits of this protection:** the key inside a Flutter app can be extracted from the app package or by inspecting its network traffic. It only stops random/automated consumption of the endpoint; it is **not** real security. Anyone who gets the key can call the API, and there is no per-user auth or rate limiting. If the key leaks, change `API_KEY` in Vercel and redeploy (the app must then ship the new key).

## Tests

```bash
pytest -q
```
`test_auth.py` covers the API key protection (no key / wrong key -> 401, correct key -> 200, `API_KEY` unset -> works without a header, `/health` open and without `model_path`).

`test_api_parity.py` compares the API with numbers produced by the notebook: the value printed in
cell 56 (raw `76.76`) and `tests/fixtures/notebook_golden_cases.json`. There is no fallback model -
if the `.joblib` is missing the tests fail on purpose.

**Regenerate the golden file from your real notebook** (recommended; the committed one was generated
from the exported `.joblib`): run `notebook/export_golden_cell.py` as the last notebook cell, then copy the
resulting `notebook_golden_cases.json` to `tests/fixtures/`.

## Continuous integration
`.github/workflows/tests.yml` runs `pytest -q` on every push and pull request (Python 3.12, `pip install -r requirements-dev.txt`). The `.joblib` model and the golden fixture must be committed, because the tests fail on purpose when they are missing.

## Deploy to Vercel

1. `pytest -q` must be green.
2. Push to GitHub and import the repo in Vercel (or run `npx vercel` / `npx vercel --prod` in this folder).
   Vercel detects FastAPI from `requirements.txt` and loads `app` from `index.py`.
3. In the build logs check that Vercel picked `index.py` as the entrypoint.
4. Verify the **deployed** URL (use the production domain, not a preview URL):
   ```bash
   curl https://<your-project>.vercel.app/health
   curl -X POST https://<your-project>.vercel.app/predict -H "Content-Type: application/json" \
     -d '{"sleep_hours":8,"study_hours_per_day":6,"stress_level":3,"phone_usage_hours":2,"focus_level_1_5":5}'
   ```
   If you set `API_KEY`, add `-H "X-API-Key: <your-key>"` to the `/predict` call, and also confirm that the call **without** the header returns `401`.
   Expect `{"productivity_score":77}`. Only then hand the URL (and the key) to the Flutter developer.

Notes
- Dependencies are ~360 MB uncompressed (limit 500 MB). Don't add heavy packages.
- If you get `401` on a Vercel URL, Deployment Protection is on for that URL - use the production domain or adjust the setting. (To tell the two apart: this API's own 401 is JSON, `{"detail": "Invalid or missing API key."}`; Vercel's protection answers with its own login page, not this JSON.)
- Authentication is only the optional shared API key described above; without `API_KEY` set, anyone with the URL can call `/predict`.
- CORS is open (`allow_origins=["*"]`), so browsers on any site can call the API; the key (if set) is the only gate.
- First request after idle time is slower (cold start: imports pandas/scikit-learn and loads the model).

## Updating the model
Re-run the notebook, replace `models/productivity_linear_model.joblib`, copy the notebook's exact
`scikit-learn`, `numpy`, `pandas` versions into `requirements.txt` (a pickle must be loaded with the
version it was saved with - currently scikit-learn 1.6.1), regenerate the golden fixture, run `pytest`.

`cap_and_dampen_study` was defined in the notebook's `__main__` when the model was pickled, so
`app/transformers.py` registers it on `__main__` before loading. If you ever move/rename the function in the
notebook, the pickle changes with it.
