import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import MessageFeedback


class FeedbackRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def create(
        self,
        *,
        id: uuid.UUID,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
        message_id: str,
        rating: int,
        comment: str | None = None,
    ) -> MessageFeedback:
        row = MessageFeedback(
            id=id,
            conversation_id=conversation_id,
            user_id=user_id,
            message_id=message_id,
            rating=rating,
            comment=comment,
        )
        self._session.add(row)
        return row

    async def get_for_message(
        self, conversation_id: uuid.UUID, message_id: str, user_id: uuid.UUID
    ) -> MessageFeedback | None:
        stmt = select(MessageFeedback).where(
            MessageFeedback.conversation_id == conversation_id,
            MessageFeedback.message_id == message_id,
            MessageFeedback.user_id == user_id,
        )
        return (await self._session.execute(stmt)).scalars().first()

    async def list_recent(
        self, rating: int | None = None, limit: int = 100
    ) -> list[MessageFeedback]:
        stmt = select(MessageFeedback).order_by(MessageFeedback.created_at.desc())
        if rating is not None:
            stmt = stmt.where(MessageFeedback.rating == rating)
        stmt = stmt.limit(limit)
        return list((await self._session.execute(stmt)).scalars().all())
