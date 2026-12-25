from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field


def _plain(text: str) -> str:
    if "\0" in text:
        raise ValueError("There is a character that isn't text")
    return text.strip()


class Paper(BaseModel):
    """Empty for no paper."""

    url: Annotated[
        str,
        Field(max_length=500, pattern=r"^\s*(https?://[^\s<>\"]+)?\s*$"),
        AfterValidator(_plain),
    ] = ""
    title: Annotated[str, Field(max_length=300), AfterValidator(_plain)] = ""
    authors: Annotated[str, Field(max_length=1000), AfterValidator(_plain)] = ""
    abstract: Annotated[str, Field(max_length=5000), AfterValidator(_plain)] = ""


class PublicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    uuid: UUID
    status: str
    paper: Paper | None
    reason: str
    version: int
    created_at: datetime
    decided_at: datetime | None


class RequestOut(PublicationOut):
    """For admins, with what it is about."""

    algorithm_uuid: UUID
    algorithm_name: str
    algorithm_description: str
    owner_name: str
    owner_email: str | None


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approved: bool
    reason: Annotated[str, Field(max_length=500), AfterValidator(_plain)] = ""
