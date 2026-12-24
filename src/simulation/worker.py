"""
Entrypoint of the process that runs one of the algorithms that come with the system.

Reads the run from the standard input and writes the outcome, as one line of JSON, to
the standard output. Everything heavy goes straight to the file storage.
"""

import json
import sys
import time
import traceback

from src.simulation.errors import SimulationError
from src.simulation.files import download_json, upload_json
from src.simulation.simulate import problem_of, run_simulation


def execute(run: dict) -> dict:
    started = time.monotonic()
    trace, metrics = run_simulation(run, download_json(run["input_url"]))
    return {
        "ok": True,
        "trace_bytes": upload_json(run["trace_upload_url"], trace),
        "metrics_bytes": upload_json(run["metrics_upload_url"], metrics),
        "summary": {
            **trace["summary"],
            "seconds": round(time.monotonic() - started, 2),
        },
    }


def main() -> None:
    # Algorithms may print; only the outcome can go to the real standard output
    outcome, sys.stdout = sys.stdout, sys.stderr
    try:
        result = execute(json.load(sys.stdin))
    except Exception as error:
        if not isinstance(error, SimulationError):
            traceback.print_exc()
        result = {"ok": False, "error": problem_of(error)}
    print(json.dumps(result), file=outcome, flush=True)


if __name__ == "__main__":
    main()
