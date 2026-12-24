"""JSON has no infinity, and other languages refuse Python's version of it."""

import math
from typing import Any


def replace_non_finite(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): replace_non_finite(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [replace_non_finite(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        if math.isnan(value):
            return None
        return "Infinity" if value > 0 else "-Infinity"
    return value


def restore_infinity(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: restore_infinity(v) for k, v in value.items()}
    if isinstance(value, list):
        return [restore_infinity(v) for v in value]
    if value in ("Infinity", "-Infinity"):
        return float(value)
    return value
