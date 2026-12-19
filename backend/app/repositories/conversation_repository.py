import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Conversation


class ConversationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def create(
        self,
        *,
        id: uuid.UUID,
        user_id: uuid.UUID,
        title: str,
        model: str,
        workspace_ref: str | None,
        project_id: uuid.UUID | None = None,
    ) -> Conversation:
        conversation = Conversation(
            id=id,
            user_id=user_id,
            title=title,
            model=model,
            workspace_ref=workspace_ref,
            project_id=project_id,
        )
        self._session.add(conversation)
        return conversation

    async def get(self, conversation_id: uuid.UUID) -> Conversation | None:
        return await self._session.get(Conversation, conversation_id)

    async def get_for_user(
        self,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> Conversation | None:
        stmt = select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
            Conversation.status == "active",
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list_for_user(
        self, user_id: uuid.UUID, limit: int = 100
    ) -> list[Conversation]:
        stmt = (
            select(Conversation)
            .where(Conversation.user_id == user_id, Conversation.status == "active")
            .order_by(Conversation.updated_at.desc())
            .limit(limit)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def list_by_project(
        self, project_id: uuid.UUID, *, for_update: bool = False
    ) -> list[Conversation]:
        stmt = select(Conversation).where(Conversation.project_id == project_id)
        if for_update:
            # 永久删除项目时，所有会话均要脱离，并与文件写入串行。
            stmt = stmt.order_by(Conversation.id).with_for_update()
        else:
            stmt = stmt.where(Conversation.status == "active")
        return list((await self._session.execute(stmt)).scalars().all())

    async def find_project_workspace_ref(self, project_id: uuid.UUID) -> str | None:
        """项目内任一还活着的会话记下的沙箱 ref（同项目会话共享容器）。"""
        stmt = (
            select(Conversation.workspace_ref)
            .where(
                Conversation.project_id == project_id,
                Conversation.status == "active",
                Conversation.workspace_ref.is_not(None),
            )
            .order_by(Conversation.updated_at.desc())
            .limit(1)
        )
        return (await self._session.execute(stmt)).scalars().first()

    async def list_with_workspace_ref(self) -> list[Conversation]:
        """所有带 workspace_ref 的活跃会话（回收沙箱时用，不按用户过滤）。"""
        stmt = select(Conversation).where(
            Conversation.status == "active",
            Conversation.workspace_ref.is_not(None),
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def delete(self, conversation: Conversation) -> None:
        await self._session.delete(conversation)
