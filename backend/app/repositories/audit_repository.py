import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog


class AuditRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def record(
        self,
        *,
        action: str,
        user_id: uuid.UUID | None = None,
        conversation_id: uuid.UUID | None = None,
        detail: dict | None = None,
    ) -> AuditLog:
        """追加一条审计日志；不 commit，由调用方与业务变更同事务提交。"""
        row = AuditLog(
            action=action,
            user_id=user_id,
            conversation_id=conversation_id,
            detail=detail or {},
        )
        self._session.add(row)
        return row

    async def list_for_user(
        self, user_id: uuid.UUID, limit: int = 100
    ) -> list[AuditLog]:
        stmt = (
            select(AuditLog)
            .where(AuditLog.user_id == user_id)
            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .limit(limit)
        )
        return list((await self._session.execute(stmt)).scalars().all())
