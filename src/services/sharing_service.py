from typing import TypeVar
from uuid import UUID

from fastapi_async_sqlalchemy import db
from sqlalchemy import and_, delete, false, or_, select, true

from src.database.models.account_model import AccountModel
from src.database.models.share_model import PRIVATE, PUBLIC, ShareModel
from src.exceptions.http_exceptions import (
    AdminOnlyException,
    NeedsApprovalException,
    NotFoundException,
)
from src.schemas.sharing_schema import Scope, Sharing
from src.utils.dependencies import Owner

Model = TypeVar("Model")


class SharingService:
    """
    Who can see each algorithm, scenario and run. Seeing includes using it in a run, but
    only the owner changes it. What someone can't see doesn't exist for them.
    """

    @staticmethod
    def _shared_with(model, owner: Owner):
        if not owner.shared_email:
            return false()
        return model.uuid.in_(
            select(ShareModel.resource_uuid).where(
                ShareModel.email == owner.shared_email
            )
        )

    @classmethod
    def in_scope(cls, model, owner: Owner, scope: Scope):
        """The condition of a list."""
        mine = model.owner_id == owner.id
        shared = and_(model.owner_id != owner.id, cls._shared_with(model, owner))
        public = model.visibility == PUBLIC
        if scope is Scope.EVERYONE:
            if not owner.unlimited:
                raise AdminOnlyException()
            return true()
        if scope is Scope.STANDARD:
            if not hasattr(model, "standard"):
                return false()
            # Admins also see the ones they hid
            seen = true() if owner.unlimited else public
            return and_(model.standard.is_not(None), seen)
        return {
            Scope.MINE: mine,
            Scope.SHARED: shared,
            Scope.PUBLIC: public,
            Scope.AVAILABLE: or_(mine, shared, public),
        }[scope]

    @classmethod
    async def find(
        cls,
        model: type[Model],
        owner: Owner,
        scope: Scope,
        search: str,
        columns: tuple,
        limit: int,
        offset: int,
        **filters,
    ) -> list[Model]:
        """The newest first, with the text in one of the columns or in the owner."""
        query = select(model).where(cls.in_scope(model, owner, scope))
        if scope is Scope.AVAILABLE and hasattr(model, "standard"):
            # The ones that come with the system have their own list
            query = query.where(model.standard.is_(None))
        if filters:
            query = query.filter_by(**filters)
        if text := search.strip():
            found = [
                column.icontains(text, autoescape=True)
                for column in (*columns, model.owner_name)
            ]
            if owner.unlimited:
                found.append(
                    model.owner_id.in_(
                        select(AccountModel.owner_id).where(
                            AccountModel.email.icontains(text, autoescape=True)
                        )
                    )
                )
            query = query.where(or_(*found))
        result = await db.session.execute(
            query.order_by(model.id.desc()).limit(limit).offset(offset)
        )
        return await cls.seen_by(owner, list(result.scalars().all()))

    @classmethod
    async def view(cls, model: type[Model], owner: Owner, uuid: UUID) -> Model:
        """For anyone who can see it, also only by having its address."""
        scope = Scope.EVERYONE if owner.unlimited else Scope.AVAILABLE
        item = await model.get(
            model.uuid == uuid,
            or_(cls.in_scope(model, owner, scope), model.opens_by_link()),
        )
        if item is None:
            raise NotFoundException(model)
        return (await cls.seen_by(owner, [item]))[0]

    @staticmethod
    async def seen_by(owner: Owner, items: list[Model]) -> list[Model]:
        """Says whose each one is, from the side of this person."""
        emails: dict[int, str] = {}
        if owner.unlimited and items:
            result = await db.session.execute(
                select(AccountModel.owner_id, AccountModel.email).where(
                    AccountModel.owner_id.in_({item.owner_id for item in items})
                )
            )
            emails = dict(result.tuples().all())
        for item in items:
            item.mine = item.is_changed_by(owner)
            item.owner_email = emails.get(item.owner_id)
        return items

    @classmethod
    async def get(cls, model, owner: Owner, uuid: UUID) -> Sharing:
        """Only the owner and admins know with whom it was shared."""
        item = await cls.view(model, owner, uuid)
        if not item.mine and not owner.unlimited:
            raise NotFoundException(model)
        return await cls._of(item)

    @classmethod
    async def change(cls, model, owner: Owner, uuid: UUID, sharing: Sharing) -> Sharing:
        item = await cls.view(model, owner, uuid)
        if item.mine:
            becomes_public = sharing.visibility == PUBLIC != item.visibility
            if model.needs_approval and becomes_public and not owner.unlimited:
                raise NeedsApprovalException()
            await item.update(visibility=sharing.visibility)
            await cls.forget(uuid)
            db.session.add_all(
                ShareModel(resource_uuid=uuid, email=email)
                for email in sorted(set(sharing.emails) - {owner.email})
            )
        elif owner.unlimited and sharing.visibility == PRIVATE:
            # An admin can take something out of the public list, and nothing else
            await item.update(visibility=PRIVATE)
        else:
            raise NotFoundException(model)
        await db.session.flush()
        return await cls._of(item)

    @staticmethod
    async def forget(uuid: UUID) -> None:
        """When it is deleted, or shared again from the start."""
        await db.session.execute(
            delete(ShareModel).where(ShareModel.resource_uuid == uuid)
        )

    @staticmethod
    async def _of(item) -> Sharing:
        result = await db.session.execute(
            select(ShareModel.email)
            .where(ShareModel.resource_uuid == item.uuid)
            .order_by(ShareModel.email)
        )
        return Sharing.model_construct(
            visibility=item.visibility, emails=list(result.scalars().all())
        )
