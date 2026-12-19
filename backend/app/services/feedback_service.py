"""用户对回复的赞/踩：落库供运营查看，踩的案例可导入评测回归集。"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError, ConversationNotFound, ErrorCode
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.feedback_repository import FeedbackRepository


class FeedbackService:
    def __init__(
        self,
        db: AsyncSession,
        *,
        feedback: FeedbackRepository,
        conversations: ConversationRepository,
    ) -> None:
        self._db = db
        self._feedback = feedback
        self._conversations = conversations

    async def submit(
        self,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
        *,
        message_id: str,
        rating: int,
        comment: str | None = None,
    ) -> dict:
        conversation = await self._conversations.get_for_user(conversation_id, user_id)
        if conversation is None:
            raise ConversationNotFound()
        if rating not in (-1, 1):
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "评分只能是 1（赞）或 -1（踩）", 400
            )
        clean_comment = (comment or "").strip()[:1000] or None
        row = await self._feedback.get_for_message(conversation_id, message_id, user_id)
        if row is None:
            row = self._feedback.create(
                id=uuid.uuid4(),
                conversation_id=conversation_id,
                user_id=user_id,
                message_id=message_id,
                rating=rating,
                comment=clean_comment,
            )
        else:
            row.rating = rating
            row.comment = clean_comment
            row.created_at = datetime.now(UTC)
        await self._db.commit()
        await self._db.refresh(row)
        return {
            "id": row.id,
            "conversation_id": row.conversation_id,
            "message_id": row.message_id,
            "rating": row.rating,
            "comment": row.comment,
            "created_at": row.created_at,
        }

    async def list_recent(
        self, rating: int | None = None, limit: int = 100
    ) -> list[dict]:
        rows = await self._feedback.list_recent(rating=rating, limit=limit)
        return [
            {
                "id": row.id,
                "conversation_id": row.conversation_id,
                "user_id": row.user_id,
                "message_id": row.message_id,
                "rating": row.rating,
                "comment": row.comment,
                "created_at": row.created_at,
            }
            for row in rows
        ]
