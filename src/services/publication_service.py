from datetime import datetime
from uuid import UUID

from fastapi_async_sqlalchemy import db
from sqlalchemy import delete, select

from src.database.models.account_model import AccountModel
from src.database.models.algorithm_model import AlgorithmModel
from src.database.models.publication_model import (
    APPROVED,
    PENDING,
    REFUSED,
    PublicationModel,
)
from src.database.models.share_model import PUBLIC
from src.exceptions.http_exceptions import NotFoundException
from src.schemas.algorithm_schema import AlgorithmOut
from src.schemas.publication_schema import (
    Decision,
    Paper,
    PublicationOut,
    RequestOut,
)
from src.services.algorithm_service import AlgorithmService
from src.services.sharing_service import SharingService
from src.utils.dependencies import Owner


class PublicationService:
    """Algorithms are only for everyone after an admin reads them."""

    @classmethod
    async def ask(cls, owner: Owner, uuid: UUID, paper: Paper) -> PublicationModel:
        """
        Also to change the paper of one that is already public, which stays as it is
        until the answer. Asking again replaces what was waiting. Admins don't wait.
        While it waits, who has its address can already open it.
        """
        algorithm = await AlgorithmService.own_locked(owner, uuid)
        await cls._forget_pending(algorithm)
        publication = await PublicationModel.new(
            algorithm_id=algorithm.id,
            version=algorithm.latest_version,
            **{f"paper_{name}": value for name, value in paper.model_dump().items()},
        )
        if owner.unlimited:
            await cls._approve(owner, algorithm, publication)
        return publication

    @staticmethod
    async def open(owner: Owner, uuid: UUID) -> AlgorithmOut:
        """An algorithm, saying if it waits for an answer, and with the paper to come."""
        algorithm = await SharingService.view(AlgorithmModel, owner, uuid)
        out = AlgorithmOut.model_validate(algorithm)
        pending = await PublicationModel.get(algorithm_id=algorithm.id, status=PENDING)
        if pending is not None:
            out.waiting = True
            out.paper = out.paper or (pending.paper and Paper(**pending.paper))
        return out

    @classmethod
    async def last(cls, owner: Owner, uuid: UUID) -> PublicationModel | None:
        """For its owner and admins."""
        algorithm = await SharingService.view(AlgorithmModel, owner, uuid)
        if not algorithm.mine and not owner.unlimited:
            raise NotFoundException(AlgorithmModel)
        result = await db.session.execute(
            select(PublicationModel)
            .where(PublicationModel.algorithm_id == algorithm.id)
            .order_by(PublicationModel.id.desc())
            .limit(1)
        )
        publication = result.scalars().first()
        return publication

    @classmethod
    async def give_up(cls, owner: Owner, uuid: UUID) -> None:
        await cls._forget_pending(await AlgorithmService.own_locked(owner, uuid))

    @classmethod
    async def pending(cls, limit: int, offset: int) -> list[RequestOut]:
        """The oldest first."""
        result = await db.session.execute(
            select(PublicationModel, AlgorithmModel, AccountModel.email)
            .join(AlgorithmModel, AlgorithmModel.id == PublicationModel.algorithm_id)
            .outerjoin(AccountModel, AccountModel.owner_id == AlgorithmModel.owner_id)
            .where(PublicationModel.status == PENDING)
            .order_by(PublicationModel.id)
            .limit(limit)
            .offset(offset)
        )
        return [
            RequestOut(
                **PublicationOut.model_validate(publication).model_dump(),
                algorithm_uuid=algorithm.uuid,
                algorithm_name=algorithm.name,
                algorithm_description=algorithm.description,
                owner_name=algorithm.owner_name,
                owner_email=email,
            )
            for publication, algorithm, email in result.all()
        ]

    @classmethod
    async def decide(
        cls, admin: Owner, uuid: UUID, decision: Decision
    ) -> PublicationModel:
        """
        What was asked again meanwhile has another number, so nobody approves something
        that they didn't read.
        """
        result = await db.session.execute(
            select(PublicationModel)
            .filter_by(uuid=uuid, status=PENDING)
            .with_for_update()
        )
        publication = result.scalars().first()
        if publication is None:
            raise NotFoundException(PublicationModel)
        if decision.approved:
            algorithm = await AlgorithmModel.get_by_id(publication.algorithm_id)
            await cls._approve(admin, algorithm, publication)
        else:
            await cls._answer(admin, publication, REFUSED, decision.reason)
        return publication

    @classmethod
    async def _approve(
        cls, admin: Owner, algorithm: AlgorithmModel, publication: PublicationModel
    ) -> None:
        await cls._answer(admin, publication, APPROVED)
        await algorithm.update(
            visibility=PUBLIC,
            paper_url=publication.paper_url,
            paper_title=publication.paper_title,
            paper_authors=publication.paper_authors,
            paper_abstract=publication.paper_abstract,
        )

    @staticmethod
    async def _answer(
        admin: Owner, publication: PublicationModel, status: str, reason: str = ""
    ) -> None:
        await publication.update(
            status=status,
            reason=reason,
            decided_by=admin.id,
            decided_at=datetime.utcnow(),
        )

    @staticmethod
    async def _forget_pending(algorithm: AlgorithmModel) -> None:
        await db.session.execute(
            delete(PublicationModel).where(
                PublicationModel.algorithm_id == algorithm.id,
                PublicationModel.status == PENDING,
            )
        )
