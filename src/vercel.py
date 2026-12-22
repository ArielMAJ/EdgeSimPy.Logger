"""
Entrypoint on Vercel, which has no step to update the database when deploying. So each
new instance does it before its first request. It does nothing when it is up to date, and
only one instance does it at a time.
"""

from pathlib import Path

from alembic import command
from alembic.config import Config as AlembicConfig

from src.app import get_app

PROJECT = Path(__file__).parent.parent
alembic = AlembicConfig(PROJECT / "alembic.ini")
alembic.set_main_option("script_location", str(PROJECT / "src/database/alembic"))
command.upgrade(alembic, "head")

app = get_app()
