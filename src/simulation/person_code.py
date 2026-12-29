"""Prepares the code of an algorithm to run. Only used inside the sandbox."""

import builtins
import sys
import traceback

from src.simulation.checker import check
from src.simulation.errors import SimulationError
from src.simulation.rules import ALLOWED_MODULES, ENTRY, FORBIDDEN_NAMES

MODULE = "person_algorithm"
FILE = "algorithm.py"

FORBIDDEN_EVENTS = (
    "ctypes.",
    "ftplib.",
    "os.",
    "pty.",
    "shutil.",
    "signal.",
    "smtplib.",
    "socket.",
    "subprocess.",
    "urllib.",
    "webbrowser.",
)
"""What Python announces before doing. Reading folders is needed to import modules."""
ALLOWED_EVENTS = {"os.listdir", "os.scandir", "os.walk", "os.fwalk"}


def load(code: str, say):
    """Returns the function to run in each step. What it prints goes to `say`."""
    if problems := check(code):
        first = problems[0]
        raise SimulationError(f"Line {first.line}: {first.message}")

    def import_allowed(name, globals=None, locals=None, fromlist=(), level=0):
        if level or name.split(".")[0] not in ALLOWED_MODULES:
            raise ImportError(f"The module {name} can't be used.")
        return builtins.__import__(name, globals, locals, fromlist, level)

    def say_all(*values, sep=" ", end="", **_):
        say(str(sep).join(map(str, values)))

    allowed = {k: v for k, v in vars(builtins).items() if k not in FORBIDDEN_NAMES}
    allowed.update(__import__=import_allowed, print=say_all)
    module = type(sys)(MODULE)
    module.__dict__["__builtins__"] = allowed
    # Dataclasses and others look for the module of a class here
    sys.modules[MODULE] = module
    compiled = compile(code, FILE, "exec")
    sys.addaudithook(_refuse)
    with explained():
        # Running it is the point: it was checked, and this process has no keys and no network
        # nosemgrep: python.lang.security.audit.exec-detected.exec-detected
        exec(compiled, module.__dict__)
    function = module.__dict__[ENTRY]

    def step(parameters=None):
        with explained():
            function(dict(parameters or {}))

    return step


class explained:
    """Says in which line of the person's code it stopped."""

    def __enter__(self):
        return self

    def __exit__(self, kind, error, trace):
        if error is None or not isinstance(error, Exception):
            return False
        lines = [
            frame.lineno
            for frame in traceback.extract_tb(trace)
            if frame.filename == FILE
        ]
        where = f"Line {lines[-1]}: " if lines else ""
        raise SimulationError(
            f"{where}{type(error).__name__}: {str(error).strip()}"[:500]
        ) from error


def _refuse(event: str, arguments: tuple) -> None:
    if event == "open":
        _, mode, flags = arguments
        writes = (isinstance(mode, str) and set(mode) & set("wax+")) or (
            isinstance(flags, int) and flags & 0o3
        )
        if not writes:
            return
    elif event in ALLOWED_EVENTS or not event.startswith(FORBIDDEN_EVENTS):
        return
    raise PermissionError(f"Algorithms can't do this ({event}).")
