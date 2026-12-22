"""
Entrypoint of the process that runs a single simulation.

Reads the run from the standard input and writes the outcome, as one line of JSON, to
the standard output. Everything heavy goes straight to the file storage.
"""

import json
import sys
import time
import traceback
from random import seed

import edge_sim_py as esp
import numpy as np
from loguru import logger

from src.esp_algorithms import algorithm_options
from src.simulation.errors import SimulationError
from src.simulation.files import download_json, upload_json
from src.simulation.trace import TraceRecorder

ALGORITHMS_MODULE = "src.esp_algorithms"


def run_simulation(run: dict, scenario: dict) -> tuple[dict, dict]:
    """Returns the trace for the viewer and the raw EdgeSimPy metrics."""
    seed(run["seed"])
    np.random.seed(run["seed"])
    recorder: TraceRecorder | None = None

    logger.remove()
    logger.add(
        lambda message: recorder and recorder.add_decision(str(message)),
        format="{message}",
        level="INFO",
        filter=lambda record: (record["name"] or "").startswith(ALGORITHMS_MODULE),
    )

    def should_stop(model: esp.Simulator) -> bool:
        if model.schedule.steps >= run["max_steps"]:
            return True
        return run["stop_when_placed"] and all(
            service.server for service in esp.Service.all()
        )

    simulator = esp.Simulator(
        tick_duration=1,
        tick_unit="seconds",
        stopping_criterion=should_stop,
        resource_management_algorithm=algorithm_options[run["algorithm"]],
        dump_interval=float("inf"),
    )
    simulator.initialize(input_file=scenario)
    if not esp.EdgeServer.all() or not esp.Service.all():
        raise SimulationError("The scenario needs at least one server and one service.")
    recorder = TraceRecorder(simulator)

    collect_metrics = simulator.monitor

    def monitor() -> None:
        collect_metrics()
        recorder.record_step()
        forget_old_requests(model_step=simulator.schedule.steps)

    simulator.monitor = monitor
    simulator.run_model()

    trace = recorder.result(
        algorithm=run["algorithm"], seed=run["seed"], maxSteps=run["max_steps"]
    )
    return trace, simulator.agent_metrics


def forget_old_requests(model_step: int) -> None:
    """
    EdgeSimPy keeps whether each user made a request in every past step, and copies all
    of it to the metrics of every step. In long runs that takes most of the memory and
    time. Only the current steps are used, and the past ones already are in the metrics.
    """
    for user in esp.User.all():
        for steps in user.making_requests.values():
            for step in [step for step in steps if int(step) < model_step]:
                del steps[step]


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
    except SimulationError as error:
        result = {"ok": False, "error": str(error)}
    except Exception as error:
        traceback.print_exc()
        details = f"{type(error).__name__}: {str(error).strip()}"[:500]
        result = {
            "ok": False,
            "error": f"The simulation stopped with an error. {details}",
        }
    print(json.dumps(result), file=outcome, flush=True)


if __name__ == "__main__":
    main()
