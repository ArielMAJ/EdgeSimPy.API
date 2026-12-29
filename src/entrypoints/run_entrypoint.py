from dataclasses import asdict

from fastapi import APIRouter, Response, status

from src.schemas.run_schema import (
    CodeToCheck,
    ProblemOut,
    RunAccepted,
    RunRequest,
)
from src.services.run_service import RunService
from src.simulation.checker import check

router = APIRouter()


@router.post("/algorithms/check", response_model=list[ProblemOut])
def check_algorithm(algorithm: CodeToCheck):
    """What stops this code from running here. It is only read, never run."""
    return [asdict(problem) for problem in check(algorithm.code)]


@router.post("/runs", response_model=RunAccepted, status_code=status.HTTP_202_ACCEPTED)
async def start_run(run: RunRequest, response: Response) -> RunAccepted:
    """Runs a simulation. Progress and outcome are reported to the Logger."""
    finished = await RunService.start(run)
    if finished:
        response.status_code = status.HTTP_200_OK
    return RunAccepted(run_uuid=run.run_uuid, finished=finished)
