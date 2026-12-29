"""
The algorithms that come with the system. Each one is a single file with a function
called `algorithm`, exactly like the ones people write, so they are also the examples.

Only code of this project goes here. What is adapted from code with another license, such
as Thea, is in https://github.com/ArielMAJ/EdgeSimPy.Algorithms and arrives like the code
of people.
"""

from dataclasses import dataclass
from importlib import import_module
from pathlib import Path


@dataclass(frozen=True)
class Paper:
    title: str
    authors: str
    url: str = ""
    abstract: str = ""


@dataclass(frozen=True)
class Example:
    id: str
    name: str
    description: str
    paper: Paper
    version: int = 1
    """Goes up when its code changes, as runs say which one they used"""

    @property
    def module(self) -> str:
        return f"{__name__}.{self.id}"

    @property
    def code(self) -> str:
        return (Path(__file__).parent / f"{self.id}.py").read_text()

    def load(self):
        return import_module(self.module).algorithm


IGNIS = Paper(
    "IGNIS: A Multi-Agent Orchestration Strategy for Latency-Sensitive "
    "Smart City Applications",
    "Tauane Sales, Ariel Menezes, Larissa Moreira, Rodrigo Moreira, Maycon Peixoto",
)

EXAMPLES = {
    example.id: example
    for example in (
        Example(
            "ignis",
            "Ignis",
            "One agent per service looks for the closest server with room.",
            IGNIS,
        ),
        Example(
            "ignis_instant",
            "Ignis (instant)",
            "Ignis, with services that start immediately, without download time.",
            IGNIS,
            version=2,
        ),
    )
}
