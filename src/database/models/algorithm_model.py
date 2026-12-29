from uuid import UUID as PyUUID
from uuid import uuid4

from sqlalchemy import (
    UUID,
    BigInteger,
    Boolean,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    false,
    select,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.database.models.model_base import ModelBase
from src.database.models.publication_model import (
    PENDING,
    HasPaper,
    PublicationModel,
)
from src.database.models.share_model import Shareable


class AlgorithmModel(Shareable, HasPaper, ModelBase):
    """The algorithm of a person. Its code is in its versions."""

    __tablename__ = "algorithms"
    needs_approval = True
    """To be shown to everyone"""

    @classmethod
    def opens_by_link(cls):
        """While an admin didn't answer. Refused, it is private again."""
        return cls.id.in_(
            select(PublicationModel.algorithm_id).where(
                PublicationModel.status == PENDING
            )
        )

    uuid: Mapped[PyUUID] = mapped_column(
        UUID(), nullable=False, unique=True, index=True, default=uuid4
    )
    owner_id: Mapped[int] = mapped_column(BigInteger(), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text(), nullable=False, default="")
    latest_version: Mapped[int] = mapped_column(Integer(), nullable=False, default=1)
    based_on: Mapped[str] = mapped_column(String(200), nullable=True)
    """What it was copied from, such as "Ignis" """
    standard: Mapped[str] = mapped_column(String(40), nullable=True, unique=True)
    """The id of one that comes with the system. It is of nobody, and only admins change
    what is said about it"""
    standard_version: Mapped[int] = mapped_column(Integer(), nullable=True)
    """The last one that came with the system. A higher one was made by an admin, when
    they could"""
    license: Mapped[str] = mapped_column(String(40), nullable=True)
    """Of one adapted from the code of others, also after an admin changes it"""
    source_url: Mapped[str] = mapped_column(String(300), nullable=True)
    """Where its code is published"""
    is_instant: Mapped[bool] = mapped_column(
        Boolean(), nullable=False, default=False, server_default=false()
    )
    """Services start at once, without download time. A copy is like the one it was made
    from, whatever its name"""

    def is_changed_by(self, owner) -> bool:
        if self.standard is not None:
            return owner.unlimited
        return super().is_changed_by(owner)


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
