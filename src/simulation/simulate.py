"""One simulation, from the scenario to its results. It touches no file and no network."""

from random import seed

import edge_sim_py as esp
import numpy as np
from loguru import logger

from src.esp_algorithms import EXAMPLES
from src.simulation import person_code
from src.simulation.errors import SimulationError
from src.simulation.trace import TraceRecorder

SPEAKERS = ("src.esp_algorithms", person_code.MODULE)
"""Modules whose logs are shown as decisions"""


def run_simulation(run: dict, scenario: dict) -> tuple[dict, dict]:
    """Returns the trace for the viewer and the raw EdgeSimPy metrics."""
    recorder: TraceRecorder | None = None

    def say(message) -> None:
        if recorder:
            recorder.add_decision(str(message))

    logger.remove()
    logger.add(
        say,
        format="{message}",
        level="INFO",
        filter=lambda record: (record["name"] or "").startswith(SPEAKERS),
    )
    if run.get("code"):
        algorithm = person_code.load(run["code"], say)
    else:
        algorithm = EXAMPLES[run["algorithm"]].load()

    # After loading, so what the code does while it loads doesn't change the scenario
    seed(run["seed"])
    np.random.seed(run["seed"])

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
        resource_management_algorithm=algorithm,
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


def problem_of(error: Exception) -> str:
    """What to tell the person who started the run."""
    if isinstance(error, SimulationError):
        return str(error)
    details = f"{type(error).__name__}: {str(error).strip()}"[:500]
    return f"The simulation stopped with an error. {details}"
