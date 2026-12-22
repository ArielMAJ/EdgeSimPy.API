from fastapi import APIRouter, Response, status

from src.esp_algorithms import algorithm_details
from src.schemas.run_schema import AlgorithmOut, RunAccepted, RunRequest
from src.services.run_service import RunService

router = APIRouter()


@router.get("/algorithms", response_model=list[AlgorithmOut])
async def list_algorithms():
    """Algorithms available for a run."""
    return algorithm_details


@router.post("/runs", response_model=RunAccepted, status_code=status.HTTP_202_ACCEPTED)
async def start_run(run: RunRequest, response: Response) -> RunAccepted:
    """Runs a simulation. Progress and outcome are reported to the Logger."""
    finished = await RunService.start(run)
    if finished:
        response.status_code = status.HTTP_200_OK
    return RunAccepted(run_uuid=run.run_uuid, finished=finished)
