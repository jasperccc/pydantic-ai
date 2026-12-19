"""项目制工作区：一个项目下的多个会话共享同一个工作区目录（inputs/ 与 outputs/）。"""

from __future__ import annotations

import logging
import uuid
from contextlib import ExitStack

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.registry import AgentRegistry
from app.core.exceptions import AppError, ErrorCode, ProjectNotFound
from app.locks import ConversationLocks
from app.models import Project
from app.repositories.audit_repository import AuditRepository
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.file_repository import FileRepository
from app.repositories.project_repository import ProjectRepository
from app.sandbox.docker import DockerSandbox
from app.sandbox.refs import parse_ref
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
        files: FileRepository,
        locks: ConversationLocks,
        sandbox: DockerSandbox,
    ) -> None:
        self._db = db
        self._projects = projects
        self._conversations = conversations
        self._storage = storage
        self._agents = agents
        self._files = files
        self._locks = locks
        self._sandbox = sandbox

    async def list(self, user_id: uuid.UUID, *, archived: bool = False) -> list[dict]:
        projects = await self._projects.list_for_user(user_id, archived=archived)
        result = []
        for project in projects:
            conversations = await self._conversations.list_by_project(project.id)
            result.append(
                {
                    "id": project.id,
                    "name": project.name,
                    "archived": project.archived,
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
        archived: bool | None = None,
    ) -> Project:
        project = await self._projects.get_for_user(
            project_id, user_id, for_update=True
        )
        if project is None:
            raise ProjectNotFound()
        if archived is not None and archived != project.archived:
            project.archived = archived
            AuditRepository(self._db).record(
                user_id=user_id,
                action="project.archived" if archived else "project.restored",
                detail={"project_id": str(project_id)},
            )
        if name is not None:
            clean = name.strip()[:80]
            if clean:
                project.name = clean
        if description is not None:
            project.description = description.strip()[:500] or None
        await self._db.commit()
        await self._db.refresh(project)
        return project

    async def delete(
        self, project_id: uuid.UUID, user_id: uuid.UUID, *, confirm: bool = False
    ) -> None:
        project = await self._projects.get_for_user(
            project_id, user_id, for_update=True
        )
        if project is None:
            raise ProjectNotFound()
        if not project.archived or not confirm:
            raise AppError(
                ErrorCode.PROJECT_DELETE_UNCONFIRMED,
                "请先归档项目，再确认永久删除全部共享文件",
                409,
            )

        # 项目行锁阻止并发恢复或加入会话，会话行锁与上传互斥。
        conversations = await self._conversations.list_by_project(
            project_id, for_update=True
        )
        ids = [c.id for c in conversations]
        refs = {c.workspace_ref for c in conversations if c.workspace_ref}
        with ExitStack() as stack:
            # 同时占用运行锁，避免从检查任务到提交删除之间又启动新任务。
            for cid in ids:
                await self._locks.acquire(str(cid))
                stack.callback(self._locks.release, str(cid))
            if await self._projects.has_pending_work(ids):
                raise AppError(
                    ErrorCode.PROJECT_BUSY,
                    "项目有正在运行或等待审批的任务，请先处理后再删除",
                    409,
                )
            await self._files.delete_for_conversations(ids)
            for conversation in conversations:
                conversation.project_id = None
                conversation.workspace_ref = None
            AuditRepository(self._db).record(
                user_id=user_id,
                action="project.deleted",
                detail={"project_id": str(project_id), "name": project.name},
            )
            await self._projects.delete(project)
            await self._db.commit()
            for cid in ids:
                self._agents.drop(str(cid))

        # 只在事务提交后清理外部资源。同一个项目中的多个会话可能共享容器。
        for value in refs:
            ref = parse_ref(value)
            if ref is not None:
                try:
                    await self._sandbox.destroy(ref)
                except Exception:
                    logger.warning(
                        "destroy project sandbox failed: %s", project_id, exc_info=True
                    )
        try:
            self._storage.delete_workspace(str(project_id))
        except Exception:
            logger.warning(
                "delete project workspace failed: %s", project_id, exc_info=True
            )
