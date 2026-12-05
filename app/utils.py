"""Shared utility functions for the productivity API."""

def clip_and_round_score(raw_score: float) -> int:
    """
    Clip raw prediction to [0, 100] and round to nearest integer.

    This matches the post-processing logic from notebook cell 56.
    Used by both the model service and tests to ensure consistency.
    """
    return int(round(max(0.0, min(100.0, raw_score))))
