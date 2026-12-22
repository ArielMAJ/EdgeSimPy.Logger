from pydantic import BaseModel


class Usage(BaseModel):
    used: int
    limit: int | None
    """Empty for admins, who have no limits."""


class UsageOut(BaseModel):
    scenarios: Usage
    saved_runs: Usage
    runs_today: Usage
    runs_at_once: Usage


class AccountsOut(BaseModel):
    full: bool
