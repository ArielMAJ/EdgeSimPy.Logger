from uuid import UUID as PyUUID

from sqlalchemy import UUID, String, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column

from src.database.models.model_base import ModelBase

PRIVATE, PUBLIC = "private", "public"
NOBODY = -1
"""The owner of what comes with the system"""


class Shareable:
    """What a person can show to others: algorithms, scenarios and runs."""

    needs_approval = False

    @classmethod
    def opens_by_link(cls):
        """The condition for who only has the address. It isn't listed for them."""
        return false()

    def is_changed_by(self, owner) -> bool:
        return self.owner_id == owner.id

    visibility: Mapped[str] = mapped_column(
        String(20), nullable=False, default=PRIVATE, index=True
    )
    owner_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    """A copy, as admins have no line in the accounts"""


class ShareModel(ModelBase):
    """
    One thing shown to one person. By email, as they may not have an account yet.
    """

    __tablename__ = "shares"
    __table_args__ = (UniqueConstraint("resource_uuid", "email"),)

    resource_uuid: Mapped[PyUUID] = mapped_column(UUID(), nullable=False)
    """Of any table, since a UUID is never repeated"""
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
