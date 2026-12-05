# ===== Golden cases for the API parity test =====
# Add as the LAST cell of the notebook (after the cell that defines final_model / X_test).
# It does not change the model: it only records what the notebook's in-memory
# `final_model` predicts, so the API test compares against the notebook itself.
import json
import pandas as pd

FEATS = ["sleep_hours", "study_hours_per_day", "stress_level", "phone_usage_hours", "focus_level_1_5"]

sampled = X_test.sample(n=25, random_state=0)[FEATS]                  # real test-split rows
edge = pd.DataFrame([                                                  # valid per API schema, incl. beyond the pipeline's clip limits
    dict(sleep_hours=3.0,  study_hours_per_day=0.5,  stress_level=5, phone_usage_hours=12.0, focus_level_1_5=1),
    dict(sleep_hours=10.0, study_hours_per_day=10.0, stress_level=1, phone_usage_hours=0.5,  focus_level_1_5=5),
    dict(sleep_hours=12.0, study_hours_per_day=15.0, stress_level=3, phone_usage_hours=2.0,  focus_level_1_5=3),
    dict(sleep_hours=8.0,  study_hours_per_day=6.0,  stress_level=3, phone_usage_hours=2.0,  focus_level_1_5=5),  # = notebook cell 56 sample
])
cases = pd.concat([sampled, edge], ignore_index=True)[FEATS]
raw = final_model.predict(cases)                                       # <- the notebook's own predictions

payload = {
    "meta": {"source": "final_model.predict inside the notebook", "note": "raw = before clipping to [0,100] and rounding"},
    "cases": [
        {"input": {"sleep_hours": float(r.sleep_hours), "study_hours_per_day": float(r.study_hours_per_day),
                   "stress_level": int(r.stress_level), "phone_usage_hours": float(r.phone_usage_hours),
                   "focus_level_1_5": int(r.focus_level_1_5)},
         "expected_raw_score": float(y)}
        for r, y in zip(cases.itertuples(index=False), raw)
    ],
}
json.dump(payload, open("notebook_golden_cases.json", "w"), indent=2)
print("wrote notebook_golden_cases.json:", len(payload["cases"]), "cases")
