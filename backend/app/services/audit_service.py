"""审计日志查询（写入在各自业务 service 的事务里完成，保证与业务变更同成败）。"""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog
from app.repositories.audit_repository import AuditRepository


class AuditService:
    def __init__(self, db: AsyncSession, *, audit: AuditRepository) -> None:
        self._db = db
        self._audit = audit

    async def list_for_user(
        self, user_id: uuid.UUID, limit: int = 100
    ) -> list[AuditLog]:
        return await self._audit.list_for_user(user_id, limit=limit)
