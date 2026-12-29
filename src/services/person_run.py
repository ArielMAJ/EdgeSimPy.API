"""
Runs an algorithm. Whoever wrote it, the code only meets the scenario, inside the sandbox.
This side has the links of the files, and doubts everything that comes back.
"""

import asyncio
import json
import time

from loguru import logger
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from src.sandbox import run_isolated
from src.sandbox.errors import NO_ANSWER
from src.schemas.run_schema import RunRequest
from src.simulation.errors import SimulationError
from src.simulation.files import download_json, upload_json
from src.simulation.json_values import replace_non_finite

MAX_ERROR_LENGTH = 1000


class Summary(BaseModel):
    """The same as `TraceRecorder.summary`. Anything else in it is dropped."""

    model_config = ConfigDict(strict=True, allow_inf_nan=False)

    steps: int = Field(ge=0, le=2000)
    servers: int = Field(ge=0)
    services: int = Field(ge=0)
    users: int = Field(ge=0)
    placedServices: int = Field(ge=0)
    requests: int = Field(ge=0)
    answeredRequests: int = Field(ge=0)
    lateRequests: int = Field(ge=0)
    waitingRequests: int = Field(ge=0)
    onTimeRate: float | None = Field(ge=0, le=1)
    averageDelay: float | None
    moves: int = Field(ge=0)
    averagePower: float


class Trace(BaseModel):
    version: int
    run: dict
    entities: dict[str, list]
    frames: list[dict] = Field(min_length=1, max_length=2001)
    summary: Summary


class Answer(BaseModel):
    ok: bool
    error: str | None = None
    trace: Trace | None = None
    metrics: dict[str, list] | None = None


async def run_person_algorithm(run: RunRequest) -> dict:
    started = time.monotonic()
    try:
        scenario = await asyncio.to_thread(download_json, str(run.input_url))
        request = {
            "algorithm": run.algorithm,
            "code": run.code,
            "seed": run.seed,
            "max_steps": run.max_steps,
            "stop_when_placed": run.stop_when_placed,
            "scenario": replace_non_finite(scenario),
        }
        answer = _read(await run_isolated(json.dumps(request).encode()))
        if not answer.ok or answer.trace is None:
            reason = (answer.error or NO_ANSWER)[:MAX_ERROR_LENGTH]
            return {"ok": False, "error": reason}
        trace, metrics = answer.trace.model_dump(), answer.metrics or {}
        return {
            "ok": True,
            "trace_bytes": await asyncio.to_thread(
                upload_json, str(run.trace_upload_url), trace
            ),
            "metrics_bytes": await asyncio.to_thread(
                upload_json, str(run.metrics_upload_url), metrics
            ),
            "summary": {
                **trace["summary"],
                "seconds": round(time.monotonic() - started, 2),
            },
        }
    except SimulationError as error:
        return {"ok": False, "error": str(error)}


def _read(answer: bytes) -> Answer:
    try:
        return Answer.model_validate(json.loads(answer))
    except (ValueError, RecursionError, ValidationError) as error:
        logger.warning(f"The sandbox gave a strange answer: {str(error)[:500]}")
        raise SimulationError(NO_ANSWER) from error
