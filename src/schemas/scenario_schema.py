from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.sharing_schema import Seen


class ScenarioCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)


class ScenarioUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    status: Literal["ready"] | None = None
    size_bytes: int | None = Field(default=None, ge=0)
    counts: dict[str, int] | None = None


class ScenarioOut(Seen):
    model_config = ConfigDict(from_attributes=True)

    uuid: UUID
    name: str
    description: str
    status: str
    file_path: str
    size_bytes: int | None
    counts: dict[str, int]
    created_at: datetime
    updated_at: datetime
