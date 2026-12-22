import gzip
import json
import math
from typing import Any

import httpx

from src.configs.env import Config
from src.simulation.errors import SimulationError

TIMEOUT = httpx.Timeout(60)


def download_json(url: str) -> dict:
    """Downloads the scenario, giving up as soon as it passes the size limit."""
    content = bytearray()
    try:
        with httpx.stream("GET", url, timeout=TIMEOUT) as response:
            response.raise_for_status()
            for chunk in response.iter_bytes():
                content += chunk
                if len(content) > Config.MAX_INPUT_BYTES:
                    limit = Config.MAX_INPUT_BYTES // 1024 // 1024
                    raise SimulationError(f"The scenario is larger than {limit} MB.")
    except httpx.HTTPError as error:
        raise SimulationError("The scenario file could not be downloaded.") from error
    try:
        data = json.loads(content)
    except ValueError as error:
        raise SimulationError("The scenario file is not valid JSON.") from error
    if not isinstance(data, dict):
        raise SimulationError("The scenario must be a JSON object.")
    return restore_infinity(data)


def upload_json(url: str, data: Any) -> int:
    """Uploads the data as gzipped JSON and returns the size of the file."""
    text = json.dumps(replace_non_finite(data), separators=(",", ":"), default=str)
    content = gzip.compress(text.encode(), compresslevel=6)
    try:
        response = httpx.put(
            url,
            content=content,
            headers={"Content-Type": "application/gzip"},
            timeout=TIMEOUT,
        )
        response.raise_for_status()
    except httpx.HTTPError as error:
        raise SimulationError("The results could not be saved.") from error
    return len(content)


def replace_non_finite(value: Any) -> Any:
    """JSON has no infinity, and other languages refuse Python's version of it."""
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
