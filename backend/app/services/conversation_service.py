from __future__ import annotations

import logging
import uuid
from typing import Any

from pydantic_ai.conversation import Conversation as StoredConversation
from pydantic_ai.usage import RunUsage
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.registry import AgentRegistry
from app.core.config import settings
from app.core.exceptions import (
    AppError,
    CheckpointNotFound,
    ConversationNotFound,
    ErrorCode,
    ProjectNotFound,
    UnsupportedModel,
)
from app.harness.store import HarnessConversationHistory
from app.locks import ConversationLocks
from app.models import Conversation
from app.repositories.audit_repository import AuditRepository
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.project_repository import ProjectRepository
from app.repositories.run_repository import RunRepository, UsageTotals
from app.sandbox.docker import DockerSandbox
from app.sandbox.refs import parse_ref
from app.services.checkpoints import load_checkpoint
from app.services.run_hub import RunHub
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
        hub: RunHub | None = None,
        step_store: Any | None = None,
        projects: ProjectRepository | None = None,
    ) -> None:
        self._db = db
        self._conversations = conversations
        self._runs = runs
        self._storage = storage
        self._history = history
        self._agents = agents
        self._locks = locks
        self._sandbox = sandbox
        self._hub = hub
        self._step_store = step_store
        self._projects = projects

    async def create(
        self, user_id: uuid.UUID, project_id: uuid.UUID | None = None
    ) -> Conversation:
        conversation_id = uuid.uuid4()
        if project_id is not None:
            project = (
                await self._projects.get_for_user(project_id, user_id, for_update=True)
                if self._projects is not None
                else None
            )
            if project is None:
                raise ProjectNotFound()
            if project.archived:
                raise AppError(
                    ErrorCode.PROJECT_ARCHIVED,
                    "请先恢复已归档的项目，再新建会话",
                    409,
                )
            # 加入项目的会话共享项目工作区目录（由 ProjectService 创建时已建好）
            self._storage.ensure_workspace(str(project_id))
        else:
            self._storage.ensure_workspace(str(conversation_id))
        conversation = self._conversations.create(
            id=conversation_id,
            user_id=user_id,
            title=DEFAULT_TITLE,
            model=settings.default_model,
            # 容器在第一次对话时才创建，run 结束后把容器 ref 回写到这一列
            workspace_ref=None,
            project_id=project_id,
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

    async def list_runs(
        self, conversation_id: uuid.UUID, user_id: uuid.UUID, limit: int = 20
    ) -> list[dict[str, Any]]:
        """会话的运行历史（含每次运行的检查点列表），给前端“运行历史”面板与重试用。"""
        await self.get(conversation_id, user_id)
        rows = await self._runs.list_by_conversation(conversation_id, limit)
        result: list[dict[str, Any]] = []
        for run in rows:
            checkpoints: list[dict[str, Any]] = []
            if self._step_store is not None:
                try:
                    snapshots = await self._step_store.list_snapshots(
                        run_id=str(run.id), include_interrupted=True
                    )
                    checkpoints = [
                        {
                            "step_index": snap.step_index,
                            "timestamp": snap.timestamp,
                            "state": getattr(snap.state, "value", str(snap.state)),
                            "message_count": len(snap.messages),
                        }
                        for snap in snapshots
                    ]
                except Exception:
                    logger.debug("list snapshots failed for %s", run.id, exc_info=True)
            result.append(
                {
                    "id": run.id,
                    "status": run.status,
                    "model": run.model,
                    "prompt_version": getattr(run, "prompt_version", "v1"),
                    "steps": run.steps,
                    "input_tokens": run.input_tokens,
                    "output_tokens": run.output_tokens,
                    "cost_usd": float(run.cost_usd or 0),
                    "duration_ms": run.duration_ms,
                    "error_code": run.error_code,
                    "error_message": run.error_message,
                    "created_at": run.created_at,
                    "finished_at": run.finished_at,
                    "checkpoints": checkpoints,
                }
            )
        return result

    async def fork_from_checkpoint(
        self, conversation_id: uuid.UUID, user_id: uuid.UUID, run_id: uuid.UUID
    ) -> Conversation:
        """从某个 run 的检查点分叉出一个新会话：复制历史消息作为起点，工作区文件不复制。"""
        source = await self.get(conversation_id, user_id)
        run = await self._runs.get(run_id)
        if run is None or run.conversation_id != conversation_id:
            raise CheckpointNotFound()
        history = await load_checkpoint(self._step_store, str(run_id))

        new_id = uuid.uuid4()
        cid = str(new_id)
        self._storage.ensure_workspace(cid)
        conversation = self._conversations.create(
            id=new_id,
            user_id=user_id,
            title=f"{source.title} · 分叉",
            model=source.model,
            workspace_ref=None,
        )
        try:
            store = self._history.raw_store
            seeded = StoredConversation(
                messages=history, usage=RunUsage(), conversation_id=cid
            )
            await store.save(seeded, scope=str(user_id))
            AuditRepository(self._db).record(
                user_id=user_id,
                conversation_id=new_id,
                action="conversation.fork",
                detail={
                    "from_conversation": str(conversation_id),
                    "from_run": str(run_id),
                },
            )
            await self._db.commit()
        except Exception:
            await self._db.rollback()
            self._storage.delete_workspace(cid)
            raise
        await self._db.refresh(conversation)
        return conversation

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
        if self._hub is not None:
            self._hub.discard_conversation(cid)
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
        shared = conversation.project_id is not None
        if workspace_ref is not None and not shared:
            try:
                await self._sandbox.destroy(workspace_ref)
            except Exception:
                logger.warning(
                    "sandbox destroy failed for %s", conversation_id, exc_info=True
                )
        if not shared:
            self._storage.delete_workspace(cid)
