from __future__ import annotations

import logging
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.registry import AgentRegistry
from app.core.config import settings
from app.core.exceptions import ConversationNotFound, UnsupportedModel
from app.harness.store import HarnessConversationHistory
from app.locks import ConversationLocks
from app.models import Conversation
from app.repositories.audit_repository import AuditRepository
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.run_repository import RunRepository, UsageTotals
from app.sandbox.docker import DockerSandbox
from app.sandbox.refs import parse_ref
from app.storage.local import LocalStorage
from app.utils.title import DEFAULT_TITLE

logger = logging.getLogger(__name__)


class ConversationService:
    """会话相关用例：创建、列表、详情、消息历史、删除。事务边界在本层。"""

    def __init__(
        self,
        db: AsyncSession,
        *,
        conversations: ConversationRepository,
        runs: RunRepository,
        storage: LocalStorage,
        history: HarnessConversationHistory,
        agents: AgentRegistry,
        locks: ConversationLocks,
        sandbox: DockerSandbox,
    ) -> None:
        self._db = db
        self._conversations = conversations
        self._runs = runs
        self._storage = storage
        self._history = history
        self._agents = agents
        self._locks = locks
        self._sandbox = sandbox

    async def create(self, user_id: uuid.UUID) -> Conversation:
        conversation_id = uuid.uuid4()
        self._storage.ensure_workspace(str(conversation_id))
        conversation = self._conversations.create(
            id=conversation_id,
            user_id=user_id,
            title=DEFAULT_TITLE,
            model=settings.default_model,
            # 容器在第一次对话时才创建，run 结束后把容器 ref 回写到这一列
            workspace_ref=None,
        )
        await self._db.commit()
        await self._db.refresh(conversation)
        return conversation

    async def list(self, user_id: uuid.UUID, limit: int = 100) -> list[Conversation]:
        return await self._conversations.list_for_user(user_id, limit)

    async def get(self, conversation_id: uuid.UUID, user_id: uuid.UUID) -> Conversation:
        conversation = await self._conversations.get_for_user(conversation_id, user_id)
        if conversation is None:
            raise ConversationNotFound()
        return conversation

    async def get_detail(
        self, conversation_id: uuid.UUID, user_id: uuid.UUID
    ) -> tuple[Conversation, UsageTotals]:
        conversation = await self.get(conversation_id, user_id)
        totals = await self._runs.usage_summary(conversation_id)
        return conversation, totals

    async def update_model(
        self, conversation_id: uuid.UUID, user_id: uuid.UUID, model: str
    ) -> Conversation:
        conversation = await self.get(conversation_id, user_id)
        if model not in settings.model_options:
            raise UnsupportedModel(model, settings.model_options)
        if conversation.model != model:
            conversation.model = model
            # 让 AgentRegistry 下次按新模型重新装配 Agent
            self._agents.drop(str(conversation_id))
            await self._db.commit()
            await self._db.refresh(conversation)
        return conversation

    async def messages(
        self, conversation_id: uuid.UUID, user_id: uuid.UUID
    ) -> list[dict[str, Any]]:
        await self.get(conversation_id, user_id)
        return await self._history.load_messages(str(conversation_id), str(user_id))

    async def delete(self, conversation_id: uuid.UUID, user_id: uuid.UUID) -> None:
        conversation = await self.get(conversation_id, user_id)
        cid = str(conversation_id)
        workspace_ref = parse_ref(conversation.workspace_ref)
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
        AuditRepository(self._db).record(
            user_id=user_id,
            conversation_id=conversation_id,
            action="conversation.delete",
            detail={"title": conversation.title},
        )
        await self._conversations.delete(conversation)
        await self._db.commit()
        if workspace_ref is not None:
            try:
                await self._sandbox.destroy(workspace_ref)
            except Exception:
                logger.warning(
                    "sandbox destroy failed for %s", conversation_id, exc_info=True
                )
        self._storage.delete_workspace(cid)
