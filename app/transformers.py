"""Custom transformers for the productivity model pipeline.

The model was trained in a Jupyter notebook where `cap_and_dampen_study`
was defined in `__main__`. When pickled with joblib, the function reference
is stored as `__main__.cap_and_dampen_study`. This module ensures the
function is available at that path during deserialization.
"""
import sys

import numpy as np
import pandas as pd


def cap_and_dampen_study(X: pd.DataFrame) -> pd.DataFrame:
    """
    Exact custom transformer function from the training notebook (Cell 39).
    Applies square-root dampening after clipping study_hours_per_day to [0, 7]
    and sleep_hours to [0, 10].
    """
    X_copy = X.copy()
    X_copy["study_hours_per_day"] = np.sqrt(np.clip(X_copy["study_hours_per_day"], 0, 7))
    X_copy["sleep_hours"] = np.sqrt(np.clip(X_copy["sleep_hours"], 0, 10))
    return X_copy


def register_custom_transformers() -> None:
    """
    Registers `cap_and_dampen_study` onto `__main__` before `joblib.load()` is called.
    Because `productivity_linear_model.joblib` was serialized inside a Jupyter/Kaggle
    notebook where `cap_and_dampen_study` lived in `__main__`, Python's pickle loader
    looks up `__main__.cap_and_dampen_study` during deserialization under Uvicorn/Vercel.
    """
    main_module = sys.modules.get("__main__")
    if main_module is not None and not hasattr(main_module, "cap_and_dampen_study"):
        # mypy doesn't understand dynamic __main__ attribute assignment
        main_module.cap_and_dampen_study = cap_and_dampen_study  # type: ignore[attr-defined]


def verify_transformer_registration() -> bool:
    """
    Verify that the custom transformer is properly registered for joblib deserialization.
    Returns True if registered, False otherwise.
    """
    main_module = sys.modules.get("__main__")
    if main_module is None:
        return False
    registered_fn = getattr(main_module, "cap_and_dampen_study", None)
    # mypy doesn't understand dynamic __main__ attribute assignment
    return registered_fn is cap_and_dampen_study  # type: ignore[return-value]
