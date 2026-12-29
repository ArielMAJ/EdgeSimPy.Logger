from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from src.schemas.publication_schema import Paper
from src.schemas.sharing_schema import Seen

MAX_CODE_LENGTH = 100_000
"""The same as in the simulator"""


def _without_nul(text: str) -> str:
    # Postgres can't keep it
    if "\0" in text:
        raise ValueError("The code has a character that isn't text")
    return text


Code = Annotated[
    str, Field(min_length=1, max_length=MAX_CODE_LENGTH), AfterValidator(_without_nul)
]
Name = Annotated[str, Field(min_length=1, max_length=120)]
Description = Annotated[str, Field(max_length=2000)]
Note = Annotated[str, Field(max_length=200)]


class AlgorithmCreate(BaseModel):
    name: Name
    description: Description = ""
    code: Code
    note: Note = ""
    based_on: str | None = Field(default=None, max_length=200)
    """What people read, such as "Thea v1" """
    based_on_uuid: UUID | None = None
    """The one that it is a copy of, to be instant when that one is"""


class AlgorithmUpdate(BaseModel):
    name: Name | None = None
    description: Description | None = None


class VersionCreate(BaseModel):
    code: Code
    note: Note = ""
    based_on_version: int
    """The one that was open. If it isn't the last, someone would lose their changes"""


class AlgorithmOut(Seen):
    model_config = ConfigDict(from_attributes=True)

    uuid: UUID
    name: str
    description: str
    latest_version: int
    based_on: str | None
    paper: Paper | None
    waiting: bool = False
    """For an admin to show it to everyone. Until then it opens by its address"""
    standard: str | None = None
    """The id of one that comes with the system"""
    standard_version: int | None = None
    license: str | None = None
    source_url: str | None = None
    """Where its code came from"""
    is_instant: bool = False
    """Services start at once, without download time"""
    created_at: datetime
    updated_at: datetime


class StandardAlgorithm(BaseModel):
    """One that comes with the system, from the repository that has its code."""

    id: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,39}$")]
    name: Name
    description: Description = ""
    paper: Paper | None = None
    version: int = Field(ge=1)
    code: Code
    license: str | None = Field(default=None, max_length=40)
    source_url: str | None = Field(
        default=None, max_length=300, pattern=r"^https://[^\s<>\"]+$"
    )
    is_instant: bool = False


class VersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    number: int
    note: str
    created_at: datetime


class VersionWithCodeOut(VersionOut):
    code: str
