from uuid import UUID

from pydantic import (
    ConfigDict,
    AfterValidator,
    BaseModel,
    Field,
    HttpUrl,
    field_validator,
    model_validator,
)
from typing_extensions import Annotated

from src.esp_algorithms import EXAMPLES
from src.simulation.rules import MAX_CODE_LENGTH
from src.utils.storage_hosts import validate_storage_url

StorageUrl = Annotated[HttpUrl, AfterValidator(validate_storage_url)]


class RunRequest(BaseModel):
    """A run to execute. Files are exchanged by link, never in the body."""

    run_uuid: UUID
    owner_id: int
    algorithm: str = Field(max_length=50)
    """One of the examples. With code, it is only a name."""
    code: str | None = Field(default=None, min_length=1, max_length=MAX_CODE_LENGTH)
    """The algorithm of a person, which runs in the sandbox"""
    input_url: StorageUrl
    trace_upload_url: StorageUrl
    metrics_upload_url: StorageUrl
    max_steps: int = Field(default=60, ge=1, le=2000)
    seed: int = Field(default=428956419, ge=0, le=2**32 - 1)
    stop_when_placed: bool = False

    @field_validator("algorithm")
    @classmethod
    def use_the_new_name(cls, name: str) -> str:
        # Runs registered before Ignis got the name of its article
        return "ignis" if name == "smms" else name

    @model_validator(mode="after")
    def know_the_algorithm(self):
        if self.code is None and self.algorithm not in EXAMPLES:
            raise ValueError("There is no algorithm with this name")
        return self


class RunAccepted(BaseModel):
    run_uuid: UUID
    finished: bool
    """False when the run continues in the background."""


class PaperOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    title: str
    authors: str
    url: str
    abstract: str


class AlgorithmOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: str
    version: int
    code: str
    paper: PaperOut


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
