from datetime import datetime
from uuid import UUID as PyUUID
from uuid import uuid4

from sqlalchemy import (
    JSON,
    UUID,
    BigInteger,
    Boolean,
    DateTime,
    Integer,
    String,
    Text,
    and_,
    or_,
    select,
)
from sqlalchemy.orm import Mapped, column_property, mapped_column

from src.database.models.algorithm_model import AlgorithmModel
from src.database.models.model_base import ModelBase
from src.database.models.share_model import Shareable


class RunModel(Shareable, ModelBase):
    """Metadata of a simulation run. The result files live in blob storage."""

    __tablename__ = "runs"

    uuid: Mapped[PyUUID] = mapped_column(
        UUID(), nullable=False, unique=True, index=True, default=uuid4
    )
    owner_id: Mapped[int] = mapped_column(BigInteger(), nullable=False, index=True)
    scenario_uuid: Mapped[PyUUID] = mapped_column(UUID(), nullable=False, index=True)
    # Copied, so the run still makes sense after its scenario is renamed or deleted
    scenario_name: Mapped[str] = mapped_column(String(120), nullable=False)
    algorithm: Mapped[str] = mapped_column(String(50), nullable=False)
    """`custom`, or the id of one that came with the system, in the runs without a uuid"""
    algorithm_version: Mapped[int] = mapped_column(Integer(), nullable=False, default=1)
    algorithm_uuid: Mapped[PyUUID] = mapped_column(UUID(), nullable=True, index=True)
    """It may have been deleted since"""
    algorithm_name: Mapped[str] = mapped_column(String(120), nullable=True)
    """Copied for the same reason as the name of the scenario"""
    max_steps: Mapped[int] = mapped_column(Integer(), nullable=False)
    seed: Mapped[int] = mapped_column(BigInteger(), nullable=False)
    stop_when_placed: Mapped[bool] = mapped_column(
        Boolean(), nullable=False, default=False
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="created")
    error: Mapped[str] = mapped_column(Text(), nullable=True)
    trace_path: Mapped[str] = mapped_column(String(512), nullable=False)
    metrics_path: Mapped[str] = mapped_column(String(512), nullable=False)
    trace_bytes: Mapped[int] = mapped_column(BigInteger(), nullable=True)
    metrics_bytes: Mapped[int] = mapped_column(BigInteger(), nullable=True)
    summary: Mapped[dict] = mapped_column(JSON(), nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(), nullable=True)
    finished_at: Mapped[datetime] = mapped_column(DateTime(), nullable=True)


_its_algorithm = or_(
    AlgorithmModel.uuid == RunModel.algorithm_uuid,
    # The first ones only have the id
    and_(
        RunModel.algorithm_uuid.is_(None),
        AlgorithmModel.standard == RunModel.algorithm,
    ),
)

RunModel.algorithm_standard = column_property(
    select(AlgorithmModel.standard)
    .where(_its_algorithm)
    .correlate_except(AlgorithmModel)
    .scalar_subquery()
)
"""The id of its algorithm, when it comes with the system"""

RunModel.is_instant = column_property(
    select(AlgorithmModel.id)
    .where(_its_algorithm, AlgorithmModel.is_instant)
    .correlate_except(AlgorithmModel)
    .exists()
)
"""As its algorithm is now. Of one that was deleted, it isn't known, so it is false"""
