from sqlalchemy import BigInteger, Column, String, Table

from src.database.models.model_base import ModelBase

closed_tips = Table(
    "closed_tips",
    ModelBase.metadata,
    Column("owner_id", BigInteger(), primary_key=True),
    Column("tip", String(60), primary_key=True),
)
"""Each tip that each person already read and closed"""
