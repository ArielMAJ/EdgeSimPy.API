"""
The algorithms that come with the system. Each one is a single file with a function
called `algorithm`, exactly like the ones people write, so they are also the examples.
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


EXAMPLES = {
    example.id: example
    for example in (
        Example(
            "ignis",
            "Ignis",
            "One agent per service looks for the closest server with room.",
            Paper(
                "IGNIS: A Multi-Agent Orchestration Strategy for Latency-Sensitive "
                "Smart City Applications",
                "Tauane Sales, Ariel Menezes, Larissa Moreira, Rodrigo Moreira, "
                "Maycon Peixoto",
            ),
        ),
        Example(
            "thea",
            "Thea",
            "Places the most demanding applications first, weighing delay, privacy and "
            "power.",
            Paper(
                "Thea - a QoS, Privacy, and Power-aware Algorithm for Placing "
                "Applications on Federated Edges",
                "Paulo Souza, Carlos Kayser, Lucas Roges, Tiago Ferreto",
                "https://www.computer.org/csdl/proceedings-article/pdp/2023/"
                "376300a136/1NCHIMHvRoA",
            ),
            version=2,
        ),
        Example(
            "argos",
            "Argos",
            "Gives each user the closest servers of the providers they trust the most.",
            Paper(
                "Latency-aware Privacy-preserving Service Migration in Federated Edges",
                "Paulo Souza, Ângelo Crestani, Felipe Rubin, Tiago Ferreto, "
                "Fábio Rossi",
                "https://doi.org/10.5220/0011084500003200",
            ),
        ),
        Example(
            "faticanti",
            "Faticanti",
            "Places the first service of every application, then the second, by trust "
            "and distance.",
            Paper(
                "Deployment of Application Microservices in Multi-Domain Federated "
                "Fog Environments",
                "Francescomaria Faticanti, Marco Savi, Francesco De Pellegrini, "
                "Petar Kochovski, Vlado Stankovski, Domenico Siracusa",
                "https://doi.org/10.1109/COINS49042.2020.9191379",
            ),
        ),
    )
}
