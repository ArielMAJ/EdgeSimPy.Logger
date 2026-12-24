from uuid import UUID

from fastapi import APIRouter

from src.schemas.sharing_schema import Sharing
from src.services.sharing_service import SharingService
from src.utils.dependencies import CurrentOwner


def add_sharing(router: APIRouter, model) -> None:
    """The same two endpoints for everything that can be shared."""

    @router.get("/{uuid}/sharing", response_model=Sharing)
    async def get_sharing(owner: CurrentOwner, uuid: UUID):
        """Who can see it. Only for its owner and admins."""
        return await SharingService.get(model, owner, uuid)

    @router.put("/{uuid}/sharing", response_model=Sharing)
    async def change_sharing(owner: CurrentOwner, uuid: UUID, sharing: Sharing):
        """Replaces who can see it. Admins can only make it private again."""
        return await SharingService.change(model, owner, uuid, sharing)
