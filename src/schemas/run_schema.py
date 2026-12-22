from pydantic import AfterValidator, BaseModel, Field, HttpUrl
from typing_extensions import Annotated

from src.utils.enums import SimulationInputAlgorithm
from src.utils.storage_hosts import validate_storage_url

StorageUrl = Annotated[HttpUrl, AfterValidator(validate_storage_url)]


class RunRequest(BaseModel):
    """A run to execute. Files are exchanged by link, never in the body."""

    run_uuid: str = Field(min_length=1, max_length=64)
    owner_id: int
    algorithm: SimulationInputAlgorithm
    input_url: StorageUrl
    trace_upload_url: StorageUrl
    metrics_upload_url: StorageUrl
    max_steps: int = Field(default=60, ge=1, le=2000)
    seed: int = Field(default=428956419, ge=0, le=2**32 - 1)
    stop_when_placed: bool = False


class RunAccepted(BaseModel):
    run_uuid: str
    finished: bool
    """False when the run continues in the background."""


class AlgorithmOut(BaseModel):
    id: SimulationInputAlgorithm
    name: str
    description: str
