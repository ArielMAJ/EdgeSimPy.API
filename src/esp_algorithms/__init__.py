"""
The algorithms that come with the system. Each one is a single file with a function
called `algorithm`, exactly like the ones people write, so they are also the examples.
"""

from dataclasses import dataclass
from importlib import import_module
from pathlib import Path


@dataclass(frozen=True)
class Example:
    id: str
    name: str
    description: str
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


EXAMPLES = {
    example.id: example
    for example in (
        Example(
            "ignis",
            "Ignis",
            "One agent per service looks for the closest server with room.",
        ),
        Example(
            "thea",
            "Thea",
            "Central heuristic that weighs delay, privacy and power.",
        ),
    )
}
