from uuid import UUID

from fastapi import APIRouter, Query

from src.schemas.publication_schema import Decision, PublicationOut, RequestOut
from src.services.publication_service import PublicationService
from src.utils.dependencies import Admin

router = APIRouter()


@router.get("", response_model=list[RequestOut])
async def list_requests(
    _: Admin,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    """The algorithms waiting for an admin, the oldest first."""
    return await PublicationService.pending(limit, offset)


@router.post("/{uuid}/decision", response_model=PublicationOut)
async def decide(admin: Admin, uuid: UUID, decision: Decision):
    return await PublicationService.decide(admin, uuid, decision)
