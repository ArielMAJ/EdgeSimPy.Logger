import secrets
from dataclasses import dataclass
from typing import Annotated
from urllib.parse import unquote

from fastapi import Depends, Header, Request

from src.config.env import Config
from src.exceptions.http_exceptions import AdminOnlyException, CredentialsException
from src.utils.rate_limits import WRONG_KEYS, address_of


def api_key_dependency(
    request: Request, api_key: str | None = Header(None, alias="API-KEY")
) -> None:
    """
    Dependency to validate the API-KEY header.
    """
    if (
        not api_key
        or not Config.API_KEY
        or not secrets.compare_digest(api_key.encode(), Config.API_KEY.encode())
    ):
        WRONG_KEYS.consume(address_of(request))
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
    email: str = ""
    """To find what an admin gave them. Empty when the caller doesn't know it."""
    name: str = ""
    proven_email: bool = False
    """False when they still have to show that the email is theirs."""

    @property
    def shared_email(self) -> str:
        """The email that opens what others shared with it."""
        return self.email if self.proven_email else ""


def current_owner_dependency(
    owner_id: OwnerId,
    unlimited: bool = Header(False, alias="X-OWNER-UNLIMITED"),
    email: str = Header("", alias="X-OWNER-EMAIL"),
    name: str = Header("", alias="X-OWNER-NAME"),
    proven_email: bool = Header(False, alias="X-OWNER-EMAIL-PROVEN"),
) -> Owner:
    # Headers only take some characters, so the others come encoded
    return Owner(
        owner_id,
        unlimited,
        unquote(email).strip().lower(),
        unquote(name).strip(),
        proven_email,
    )


CurrentOwner = Annotated[Owner, Depends(current_owner_dependency)]


def admin_dependency(owner: CurrentOwner) -> Owner:
    if not owner.unlimited:
        raise AdminOnlyException()
    return owner


Admin = Annotated[Owner, Depends(admin_dependency)]
