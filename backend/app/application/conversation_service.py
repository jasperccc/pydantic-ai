from __future__ import annotations

import logging
import uuid
from typing import TYPE_CHECKING, Any

from app.application.ports import (
    AgentFactory,
    ConversationHistory,
    Locks,
    Storage,
    UnitOfWork,
    UsageTotals,
)
from app.core.config import settings
from app.domain.errors import ConversationNotFound
from app.domain.title import DEFAULT_TITLE

if TYPE_CHECKING:
    from app.infra.db.models import Conversation

logger = logging.getLogger(__name__)


class ConversationService:
    """会话相关用例：创建、列表、详情、消息历史、删除。事务边界在本层。"""

    def __init__(
        self,
        uow: UnitOfWork,
        *,
        storage: Storage,
        history: ConversationHistory,
        agents: AgentFactory,
        locks: Locks,
    ) -> None:
        self._uow = uow
        self._storage = storage
        self._history = history
        self._agents = agents
        self._locks = locks

    async def create(self, user_id: uuid.UUID) -> Conversation:
        conversation_id = uuid.uuid4()
        self._storage.ensure_workspace(str(conversation_id))
        conversation = self._uow.conversations.create(
            id=conversation_id,
            user_id=user_id,
            title=DEFAULT_TITLE,
            model=settings.default_model,
            workspace_ref=str(conversation_id),
        )
        await self._uow.commit()
        await self._uow.refresh(conversation)
        return conversation

    async def list(self, user_id: uuid.UUID, limit: int = 100) -> list[Conversation]:
        return await self._uow.conversations.list_for_user(user_id, limit)

    async def get(self, conversation_id: uuid.UUID, user_id: uuid.UUID) -> Conversation:
        conversation = await self._uow.conversations.get_for_user(
            conversation_id, user_id
        )
        if conversation is None:
            raise ConversationNotFound()
        return conversation

    async def get_detail(
        self, conversation_id: uuid.UUID, user_id: uuid.UUID
    ) -> tuple[Conversation, UsageTotals]:
        conversation = await self.get(conversation_id, user_id)
        totals = await self._uow.runs.usage_summary(conversation_id)
        return conversation, totals

    async def messages(
        self, conversation_id: uuid.UUID, user_id: uuid.UUID
    ) -> list[dict[str, Any]]:
        await self.get(conversation_id, user_id)
        return await self._history.load_messages(str(conversation_id), str(user_id))

    async def delete(self, conversation_id: uuid.UUID, user_id: uuid.UUID) -> None:
        conversation = await self.get(conversation_id, user_id)
        cid = str(conversation_id)
        try:
            await self._history.delete(cid, str(user_id))
        except Exception:
            logger.warning(
                "conversation store delete failed for %s",
                conversation_id,
                exc_info=True,
            )
        self._agents.drop(cid)
        self._locks.drop(cid)
        await self._uow.conversations.delete(conversation)
        await self._uow.commit()
        self._storage.delete_workspace(cid)
