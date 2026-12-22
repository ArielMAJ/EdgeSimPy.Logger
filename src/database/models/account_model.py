from sqlalchemy import BigInteger
from sqlalchemy.orm import Mapped, mapped_column

from src.database.models.model_base import ModelBase


class AccountModel(ModelBase):
    """
    An account of the SSO that has a place in this system. The SSO is shared and open,
    so having an account there is not enough.
    """

    __tablename__ = "accounts"

    owner_id: Mapped[int] = mapped_column(
        BigInteger(), nullable=False, unique=True, index=True
    )
