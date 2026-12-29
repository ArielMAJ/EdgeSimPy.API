from uuid import UUID

from pydantic import AfterValidator, BaseModel, Field, HttpUrl
from typing_extensions import Annotated

from src.simulation.rules import MAX_CODE_LENGTH
from src.utils.storage_hosts import validate_storage_url

StorageUrl = Annotated[HttpUrl, AfterValidator(validate_storage_url)]


class RunRequest(BaseModel):
    """A run to execute. Files are exchanged by link, never in the body."""

    run_uuid: UUID
    owner_id: int
    algorithm: str = Field(max_length=50)
    """Only a name, for the results"""
    code: str = Field(min_length=1, max_length=MAX_CODE_LENGTH)
    """It runs in the sandbox, whoever wrote it"""
    input_url: StorageUrl
    trace_upload_url: StorageUrl
    metrics_upload_url: StorageUrl
    max_steps: int = Field(default=60, ge=1, le=2000)
    seed: int = Field(default=428956419, ge=0, le=2**32 - 1)
    stop_when_placed: bool = False


class RunAccepted(BaseModel):
    run_uuid: UUID
    finished: bool
    """False when the run continues in the background."""


class CodeToCheck(BaseModel):
    code: str = Field(max_length=2 * MAX_CODE_LENGTH)


class ProblemOut(BaseModel):
    code: str
    message: str
    line: int
    column: int
    end_line: int
    end_column: int
    name: str | None
