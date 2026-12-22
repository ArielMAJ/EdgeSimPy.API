from enum import StrEnum, auto


class SimulationInputAlgorithm(StrEnum):
    """Algorithms that can manage the services of a simulation."""

    SMMS = auto()
    THEA = auto()
