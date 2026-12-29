from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.sharing_schema import Seen


CUSTOM = "custom"


class RunCreate(BaseModel):
    scenario_uuid: UUID
    algorithm: str = Field(default=CUSTOM, min_length=1, max_length=50)
    """The id of one that comes with the system, unless there is an `algorithm_uuid`"""
    algorithm_uuid: UUID | None = None
    algorithm_version: int | None = Field(default=None, ge=1)
    """The last one, when it isn't said"""
    max_steps: int = Field(default=60, ge=1, le=2000)
    seed: int = Field(default=428956419, ge=0, le=2**32 - 1)
    stop_when_placed: bool = False


class RunUpdate(BaseModel):
    status: Literal["running", "succeeded", "failed"]
    error: str | None = Field(default=None, max_length=4000)
    trace_bytes: int | None = Field(default=None, ge=0)
    metrics_bytes: int | None = Field(default=None, ge=0)
    summary: dict[str, Any] | None = None


class RunOut(Seen):
    model_config = ConfigDict(from_attributes=True)

    uuid: UUID
    scenario_uuid: UUID
    scenario_name: str
    algorithm: str
    algorithm_uuid: UUID | None
    algorithm_version: int
    algorithm_name: str | None
    algorithm_standard: str | None
    """The id of its algorithm, when it comes with the system"""
    is_instant: bool
    """Whether its algorithm is"""
    max_steps: int
    seed: int
    stop_when_placed: bool
    status: str
    error: str | None
    trace_path: str
    metrics_path: str
    trace_bytes: int | None
    metrics_bytes: int | None
    summary: dict[str, Any] | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class RunAlgorithmOut(BaseModel):
    """What the simulator needs to run an algorithm."""

    name: str
    version: int
    code: str
