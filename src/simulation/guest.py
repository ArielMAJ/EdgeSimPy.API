"""
Entrypoint of the process that runs the code of an algorithm, inside the sandbox.

Reads the run and its scenario from the standard input, and writes the results to the
standard output. It gets no key, no address and no link: whoever started the sandbox
moves the files.
"""

import json
import os
import sys

from src.simulation.json_values import replace_non_finite, restore_infinity
from src.simulation.simulate import problem_of, run_simulation


def main() -> None:
    # Only the results can go to the real standard output
    outcome = os.fdopen(os.dup(1), "w")
    os.dup2(2, 1)
    sys.stdout = sys.stderr
    try:
        run = json.load(sys.stdin)
        trace, metrics = run_simulation(run, restore_infinity(run.pop("scenario")))
        result = {"ok": True, "trace": trace, "metrics": metrics}
    except Exception as error:
        result = {"ok": False, "error": problem_of(error)}
    json.dump(replace_non_finite(result), outcome, separators=(",", ":"), default=str)
    outcome.flush()


if __name__ == "__main__":
    main()
