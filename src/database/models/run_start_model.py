from uuid import UUID as PyUUID

from sqlalchemy import UUID, BigInteger, Index
from sqlalchemy.orm import Mapped, mapped_column

from src.database.models.model_base import ModelBase


class RunStartModel(ModelBase):
    """
    One line for each started run. It stays when the run is deleted, so deleting runs
    doesn't give more of them in the same day.
    """

    __tablename__ = "run_starts"
    __table_args__ = (
        Index("ix_run_starts_owner_id_created_at", "owner_id", "created_at"),
        Index("ix_run_starts_created_at", "created_at"),
    )

    owner_id: Mapped[int] = mapped_column(BigInteger(), nullable=False)
    run_uuid: Mapped[PyUUID] = mapped_column(UUID(), nullable=False)
    limited: Mapped[bool] = mapped_column(nullable=False)
    """Whether it counts for the limits. The ones of admins don't."""
