from datetime import datetime
from uuid import UUID as PyUUID
from uuid import uuid4

from sqlalchemy import (
    UUID,
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.database.models.model_base import ModelBase

PENDING, APPROVED, REFUSED = "pending", "approved", "refused"


class HasPaper:
    """The paper about an algorithm. Everything is optional, and nothing is no paper."""

    paper_url: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    paper_title: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    paper_authors: Mapped[str] = mapped_column(String(1000), nullable=False, default="")
    paper_abstract: Mapped[str] = mapped_column(Text(), nullable=False, default="")

    @property
    def paper(self) -> dict[str, str] | None:
        fields = ("url", "title", "authors", "abstract")
        paper = {name: getattr(self, f"paper_{name}") for name in fields}
        return paper if any(paper.values()) else None


class PublicationModel(HasPaper, ModelBase):
    """Someone asking to show an algorithm to everyone, and what an admin answered."""

    __tablename__ = "publications"
    __table_args__ = (
        # Only one is waiting for each algorithm, also with two requests together
        Index(
            "uq_publications_pending",
            "algorithm_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
    )

    uuid: Mapped[PyUUID] = mapped_column(
        UUID(), nullable=False, unique=True, index=True, default=uuid4
    )
    algorithm_id: Mapped[int] = mapped_column(
        ForeignKey("algorithms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version: Mapped[int] = mapped_column(Integer(), nullable=False)
    """The last one when it was asked"""
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=PENDING)
    reason: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    """Of who refused it, for its owner"""
    decided_by: Mapped[int] = mapped_column(BigInteger(), nullable=True)
    decided_at: Mapped[datetime] = mapped_column(DateTime(), nullable=True)
