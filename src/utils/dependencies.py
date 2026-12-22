import secrets
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header

from src.config.env import Config
from src.exceptions.http_exceptions import CredentialsException


def api_key_dependency(api_key: str | None = Header(None, alias="API-KEY")):
    """
    Dependency to validate the API-KEY header.
    """
    if (
        not api_key
        or not Config.API_KEY
        or not secrets.compare_digest(api_key.encode(), Config.API_KEY.encode())
    ):
        raise CredentialsException()


def owner_id_dependency(owner_id: int = Header(alias="X-OWNER-ID")) -> int:
    """
    Account that owns the data. Set by the BFF after validating the login, and only
    trusted because every request also needs the API-KEY.
    """
    return owner_id


OwnerId = Annotated[int, Depends(owner_id_dependency)]


@dataclass(frozen=True)
class Owner:
    id: int
    unlimited: bool
    """Admins have no limits."""


def current_owner_dependency(
    owner_id: OwnerId, unlimited: bool = Header(False, alias="X-OWNER-UNLIMITED")
) -> Owner:
    return Owner(owner_id, unlimited)


CurrentOwner = Annotated[Owner, Depends(current_owner_dependency)]
