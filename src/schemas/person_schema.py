from datetime import datetime

from pydantic import BaseModel


class PersonOut(BaseModel):
    id: int
    """The one of the SSO"""
    name: str
    email: str
    """Empty for who didn't log in since this began to be kept"""
    joined_at: datetime
    scenarios: int
    saved_runs: int
    runs_started: int
