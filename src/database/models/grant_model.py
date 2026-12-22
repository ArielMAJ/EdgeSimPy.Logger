from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from src.database.models.model_base import ModelBase


class GrantModel(ModelBase):
    """
    What an admin gave to one person: a place in the system even when it is full, and
    limits of their own. By email, as it can be given before they have an account.
    """

    __tablename__ = "grants"

    email: Mapped[str] = mapped_column(
        String(255), nullable=False, unique=True, index=True
    )
    # Empty ones are the same as for everyone
    max_scenarios: Mapped[int] = mapped_column(Integer(), nullable=True)
    max_saved_runs: Mapped[int] = mapped_column(Integer(), nullable=True)
    max_runs_per_day: Mapped[int] = mapped_column(Integer(), nullable=True)
    max_runs_at_once: Mapped[int] = mapped_column(Integer(), nullable=True)
