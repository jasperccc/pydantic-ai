import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import PendingApproval, Project, Run


class ProjectRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def create(
        self,
        *,
        id: uuid.UUID,
        user_id: uuid.UUID,
        name: str,
        description: str | None = None,
    ) -> Project:
        project = Project(id=id, user_id=user_id, name=name, description=description)
        self._session.add(project)
        return project

    async def get(self, project_id: uuid.UUID) -> Project | None:
        return await self._session.get(Project, project_id)

    async def get_for_user(
        self, project_id: uuid.UUID, user_id: uuid.UUID, *, for_update: bool = False
    ) -> Project | None:
        stmt = select(Project).where(
            Project.id == project_id, Project.user_id == user_id
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list_for_user(
        self, user_id: uuid.UUID, limit: int = 100, *, archived: bool = False
    ) -> list[Project]:
        stmt = (
            select(Project)
            .where(Project.user_id == user_id, Project.archived == archived)
            .order_by(Project.updated_at.desc())
            .limit(limit)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def has_pending_work(self, conversation_ids: list[uuid.UUID]) -> bool:
        running = select(Run.id).where(
            Run.conversation_id.in_(conversation_ids), Run.status == "running"
        )
        waiting = select(PendingApproval.id).where(
            PendingApproval.conversation_id.in_(conversation_ids),
            PendingApproval.status == "pending",
        )
        stmt = select(running.exists() | waiting.exists())
        return bool(await self._session.scalar(stmt))

    async def delete(self, project: Project) -> None:
        await self._session.delete(project)
