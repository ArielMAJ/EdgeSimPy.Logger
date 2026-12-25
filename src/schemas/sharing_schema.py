from enum import StrEnum
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field

from src.config.env import Config


class Scope(StrEnum):
    """Whose things to list."""

    MINE = "mine"
    SHARED = "shared"
    """By others, with this person"""
    PUBLIC = "public"
    AVAILABLE = "available"
    """Everything this person can use: the three above"""
    STANDARD = "standard"
    """The ones that come with the system"""
    EVERYONE = "everyone"
    """Only for admins"""


class Seen(BaseModel):
    """What everything that can be shared says about whose it is."""

    mine: bool
    owner_name: str
    owner_email: str | None = None
    """Only for admins"""
    visibility: str


Email = Annotated[
    str,
    AfterValidator(lambda email: email.strip().lower()),
    Field(max_length=255, pattern=r"^\s*[^\s@]+@[^\s@]+\.[^\s@]+\s*$"),
]


class Sharing(BaseModel):
    visibility: Literal["private", "public"]
    emails: list[Email] = Field(default=[], max_length=Config.MAX_SHARES)
