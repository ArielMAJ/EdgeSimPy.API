import asyncio
import json
import os
import sys

from loguru import logger

from src.configs.env import Config
from src.schemas.run_schema import RunRequest
from src.services.person_run import run_person_algorithm
from src.services.run_reporter import RunReporter

PRIVATE_VARIABLES = {"API_KEY", "LOGGER_API_KEY", "LOGGER_BYPASS_SECRET"}


class RunService:
    """
    Runs every simulation in a new Python process.

    EdgeSimPy keeps its components in class attributes, so two simulations in the same
    process would mix. A separate interpreter isolates them, frees the memory when it
    ends and can be killed if it hangs.
    """

    _slots: asyncio.Semaphore | None = None
    _background: set[asyncio.Task] = set()

    @classmethod
    async def start(cls, run: RunRequest) -> bool:
        """Returns whether the run already finished."""
        if Config.WAIT_FOR_RUNS:
            await cls._execute(run)
            return True
        task = asyncio.create_task(cls._execute(run))
        # The event loop only keeps weak references to tasks
        cls._background.add(task)
        task.add_done_callback(cls._background.discard)
        return False

    @classmethod
    async def stop_all(cls) -> None:
        """Ends the runs in the background, telling the Logger about each one."""
        tasks = list(cls._background)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    @classmethod
    async def _execute(cls, run: RunRequest) -> None:
        if cls._slots is None:
            cls._slots = asyncio.Semaphore(Config.MAX_CONCURRENT_RUNS)
        reporter = RunReporter(run)
        try:
            async with cls._slots:
                if not await reporter.running():
                    logger.warning(f"Run {run.run_uuid} is no longer expected, skipped")
                    return
                result = await (
                    run_person_algorithm(run) if run.code else cls._simulate(run)
                )
            if result.pop("ok"):
                await reporter.succeeded(**result)
            else:
                await reporter.failed(result["error"])
        except asyncio.CancelledError:
            await asyncio.shield(
                reporter.failed("The simulator was restarted. Run it again.")
            )
            raise
        except Exception as error:
            logger.exception(f"Run {run.run_uuid} could not be completed: {error}")
            await reporter.failed("The simulator had an internal problem.")

    @staticmethod
    async def _simulate(run: RunRequest) -> dict:
        environment = {k: v for k, v in os.environ.items() if k not in PRIVATE_VARIABLES}
        # Vercel adds the dependencies to sys.path at runtime only
        environment["PYTHONPATH"] = os.pathsep.join(path or "." for path in sys.path)
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            "-m",
            "src.simulation.worker",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=environment,
        )
        try:
            output, errors = await asyncio.wait_for(
                process.communicate(run.model_dump_json().encode()),
                timeout=Config.RUN_TIMEOUT_SECONDS,
            )
        except asyncio.TimeoutError:
            return {
                "ok": False,
                "error": f"The simulation took more than {Config.RUN_TIMEOUT_SECONDS} "
                "seconds and was stopped. Try fewer steps or a smaller scenario.",
            }
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()

        if errors:
            logger.warning(f"Run {run.run_uuid}: {errors.decode()[-4000:]}")
        try:
            return json.loads(output)
        except json.JSONDecodeError:
            return {
                "ok": False,
                "error": "The simulation stopped unexpectedly, possibly out of memory "
                f"(exit code {process.returncode}).",
            }
