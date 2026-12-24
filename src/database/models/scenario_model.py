from uuid import UUID as PyUUID
from uuid import uuid4

from sqlalchemy import JSON, UUID, BigInteger, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.database.models.model_base import ModelBase
from src.database.models.share_model import Shareable


class ScenarioModel(Shareable, ModelBase):
    """Metadata of a simulation input. The file itself lives in blob storage."""

    __tablename__ = "scenarios"

    uuid: Mapped[PyUUID] = mapped_column(
        UUID(), nullable=False, unique=True, index=True, default=uuid4
    )
    owner_id: Mapped[int] = mapped_column(BigInteger(), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text(), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="uploading")
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger(), nullable=True)
    counts: Mapped[dict] = mapped_column(JSON(), nullable=False, default=dict)
