from uuid import UUID as PyUUID
from uuid import uuid4

from sqlalchemy import (
    UUID,
    BigInteger,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.database.models.model_base import ModelBase
from src.database.models.publication_model import HasPaper
from src.database.models.share_model import Shareable


class AlgorithmModel(Shareable, HasPaper, ModelBase):
    """The algorithm of a person. Its code is in its versions."""

    __tablename__ = "algorithms"
    needs_approval = True
    """To be shown to everyone"""

    uuid: Mapped[PyUUID] = mapped_column(
        UUID(), nullable=False, unique=True, index=True, default=uuid4
    )
    owner_id: Mapped[int] = mapped_column(BigInteger(), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text(), nullable=False, default="")
    latest_version: Mapped[int] = mapped_column(Integer(), nullable=False, default=1)
    based_on: Mapped[str] = mapped_column(String(200), nullable=True)
    """What it was copied from, such as "Ignis" """


class AlgorithmVersionModel(ModelBase):
    """The code as it was saved once. It never changes, so runs can point to it."""

    __tablename__ = "algorithm_versions"
    __table_args__ = (UniqueConstraint("algorithm_id", "number"),)

    algorithm_id: Mapped[int] = mapped_column(
        ForeignKey("algorithms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    number: Mapped[int] = mapped_column(Integer(), nullable=False)
    note: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    """What changed, in the words of who saved it"""
    code: Mapped[str] = mapped_column(Text(), nullable=False)
