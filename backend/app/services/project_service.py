"""项目制工作区：一个项目下的多个会话共享同一个工作区目录（inputs/ 与 outputs/）。"""

from __future__ import annotations

import logging
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.registry import AgentRegistry
from app.core.exceptions import AppError, ErrorCode, ProjectNotFound
from app.models import Project
from app.repositories.audit_repository import AuditRepository
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.file_repository import FileRepository
from app.repositories.project_repository import ProjectRepository
from app.storage.local import LocalStorage

logger = logging.getLogger(__name__)


class ProjectService:
    def __init__(
        self,
        db: AsyncSession,
        *,
        projects: ProjectRepository,
        conversations: ConversationRepository,
        storage: LocalStorage,
        agents: AgentRegistry,
        files: FileRepository | None = None,
    ) -> None:
        self._db = db
        self._projects = projects
        self._conversations = conversations
        self._storage = storage
        self._agents = agents
        self._files = files

    async def list(self, user_id: uuid.UUID) -> list[dict]:
        projects = await self._projects.list_for_user(user_id)
        result = []
        for project in projects:
            conversations = await self._conversations.list_by_project(project.id)
            result.append(
                {
                    "id": project.id,
                    "name": project.name,
                    "description": project.description,
                    "conversation_count": len(conversations),
                    "created_at": project.created_at,
                    "updated_at": project.updated_at,
                }
            )
        return result

    async def conversations(self, project_id: uuid.UUID, user_id: uuid.UUID) -> list:
        project = await self._projects.get_for_user(project_id, user_id)
        if project is None:
            raise ProjectNotFound()
        return await self._conversations.list_by_project(project_id)

    async def files(self, project_id: uuid.UUID, user_id: uuid.UUID) -> list:
        project = await self._projects.get_for_user(project_id, user_id)
        if project is None:
            raise ProjectNotFound()
        if self._files is None:
            return []
        return await self._files.list_by_project(project_id)

    async def create(
        self, user_id: uuid.UUID, name: str, description: str | None = None
    ) -> Project:
        clean = name.strip()[:80]
        if not clean:
            raise AppError(ErrorCode.VALIDATION_ERROR, "项目名称不能为空", 400)
        project_id = uuid.uuid4()
        self._storage.ensure_workspace(str(project_id))
        project = self._projects.create(
            id=project_id,
            user_id=user_id,
            name=clean,
            description=(description or "").strip()[:500] or None,
        )
        AuditRepository(self._db).record(
            user_id=user_id,
            action="project.created",
            detail={"project_id": str(project_id), "name": clean},
        )
        await self._db.commit()
        await self._db.refresh(project)
        return project

    async def update(
        self,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        *,
        name: str | None = None,
        description: str | None = None,
    ) -> Project:
        project = await self._projects.get_for_user(project_id, user_id)
        if project is None:
            raise ProjectNotFound()
        if name is not None:
            clean = name.strip()[:80]
            if clean:
                project.name = clean
        if description is not None:
            project.description = description.strip()[:500] or None
        await self._db.commit()
        await self._db.refresh(project)
        return project

    async def delete(self, project_id: uuid.UUID, user_id: uuid.UUID) -> None:
        project = await self._projects.get_for_user(project_id, user_id)
        if project is None:
            raise ProjectNotFound()
        # 会话保留但脱离项目（回到各自独立工作区），项目共享目录随项目删除
        for conversation in await self._conversations.list_by_project(project_id):
            conversation.project_id = None
            self._agents.drop(str(conversation.id))
        AuditRepository(self._db).record(
            user_id=user_id,
            action="project.deleted",
            detail={"project_id": str(project_id), "name": project.name},
        )
        await self._projects.delete(project)
        await self._db.commit()
        try:
            self._storage.delete_workspace(str(project_id))
        except Exception:
            logger.warning(
                "delete project workspace failed: %s", project_id, exc_info=True
            )
