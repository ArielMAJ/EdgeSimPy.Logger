from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field


class Limits(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    max_accounts: int
    max_scenarios: int
    max_algorithms: int
    max_saved_runs: int
    max_runs_at_once: int
    max_runs_per_day_overall: int


Limit = Annotated[int, Field(ge=0, le=1_000_000)]


class LimitsChange(Limits):
    """All of them, so what is saved is what was on the screen. Zero closes it."""

    max_accounts: Limit
    max_scenarios: Limit
    # The ones who don't know this limit yet don't change it
    max_algorithms: Limit | None = None
    max_saved_runs: Limit
    max_runs_at_once: Limit
    max_runs_per_day_overall: Limit


class LimitsOut(BaseModel):
    limits: Limits
    defaults: Limits
    """From the environment. Used until an admin changes something."""
    accounts: int
    """Accounts with a place in the system now"""
    runs_today: int
    """Runs all accounts with limits started in the last 24 hours"""
    changed_at: datetime | None
    changed_by: int | None


def _clean_email(email: str) -> str:
    return email.strip().lower()


class GrantChange(BaseModel):
    email: Annotated[
        str,
        AfterValidator(_clean_email),
        Field(max_length=255, pattern=r"^\s*[^\s@]+@[^\s@]+\.[^\s@]+\s*$"),
    ]
    max_scenarios: Limit | None = None
    max_algorithms: Limit | None = None
    max_saved_runs: Limit | None = None
    max_runs_at_once: Limit | None = None


class GrantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    max_scenarios: int | None
    max_algorithms: int | None
    max_saved_runs: int | None
    max_runs_at_once: int | None
