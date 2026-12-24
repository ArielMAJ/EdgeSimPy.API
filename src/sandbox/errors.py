from src.simulation.errors import SimulationError


class SandboxUnavailable(SimulationError):
    """The code did not run, and it is not its fault."""


class SandboxStopped(SimulationError):
    """The code took too long, used too much or answered nothing."""


TOO_BIG = "The results are too big. Try fewer steps or a smaller scenario."


def too_slow(seconds: int) -> str:
    return (
        f"The simulation took more than {seconds} seconds and was stopped. Look for a "
        "loop that never ends, or try fewer steps."
    )


NO_ANSWER = "The algorithm stopped the simulation unexpectedly, possibly out of memory."
