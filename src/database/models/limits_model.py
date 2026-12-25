from sqlalchemy import BigInteger, Integer
from sqlalchemy.orm import Mapped, mapped_column

from src.database.models.model_base import ModelBase


class LimitsModel(ModelBase):
    """
    One line for each time an admin changed the limits. The last one is in use, and the
    others say what they were before and who changed them.
    """

    __tablename__ = "limits"

    changed_by: Mapped[int] = mapped_column(BigInteger(), nullable=False)
    max_accounts: Mapped[int] = mapped_column(Integer(), nullable=False)
    max_scenarios: Mapped[int] = mapped_column(Integer(), nullable=False)
    # Empty in the changes made before there was this limit
    max_algorithms: Mapped[int] = mapped_column(Integer(), nullable=True)
    max_saved_runs: Mapped[int] = mapped_column(Integer(), nullable=False)
    max_runs_at_once: Mapped[int] = mapped_column(Integer(), nullable=False)
    max_runs_per_day_overall: Mapped[int] = mapped_column(Integer(), nullable=False)
