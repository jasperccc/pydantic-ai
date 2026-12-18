import uuid
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.approval import PendingApproval, RememberedPermission


class ApprovalRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def create_pending(
        self,
        *,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
        tool_call_id: str,
        tool_name: str,
        subject: str,
        reason: str,
        expires_at: datetime,
    ) -> PendingApproval:
        row = PendingApproval(
            id=uuid.uuid4(),
            conversation_id=conversation_id,
            user_id=user_id,
            tool_call_id=tool_call_id,
            tool_name=tool_name,
            subject=subject,
            reason=reason,
            status="pending",
            remember=False,
            expires_at=expires_at,
        )
        self._session.add(row)
        return row

    async def list_pending(self, conversation_id: uuid.UUID) -> list[PendingApproval]:
        stmt = (
            select(PendingApproval)
            .where(
                PendingApproval.conversation_id == conversation_id,
                PendingApproval.status == "pending",
            )
            .order_by(PendingApproval.created_at)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_pending(
        self, conversation_id: uuid.UUID, tool_call_id: str
    ) -> PendingApproval | None:
        stmt = (
            select(PendingApproval)
            .where(
                PendingApproval.conversation_id == conversation_id,
                PendingApproval.tool_call_id == tool_call_id,
                PendingApproval.status == "pending",
            )
            .order_by(PendingApproval.created_at.desc())
            .limit(1)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list_pending_by_call_ids(
        self, conversation_id: uuid.UUID, tool_call_ids: list[str]
    ) -> list[PendingApproval]:
        if not tool_call_ids:
            return []
        stmt = select(PendingApproval).where(
            PendingApproval.conversation_id == conversation_id,
            PendingApproval.tool_call_id.in_(tool_call_ids),
            PendingApproval.status == "pending",
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def supersede_pending(
        self, conversation_id: uuid.UUID, now: datetime
    ) -> None:
        stmt = (
            update(PendingApproval)
            .where(
                PendingApproval.conversation_id == conversation_id,
                PendingApproval.status == "pending",
            )
            .values(status="superseded", decided_at=now)
        )
        await self._session.execute(stmt)

    async def get(self, approval_id: uuid.UUID) -> PendingApproval | None:
        return await self._session.get(PendingApproval, approval_id)

    async def list_due(self, now: datetime) -> list[PendingApproval]:
        stmt = (
            select(PendingApproval)
            .where(
                PendingApproval.status == "pending",
                PendingApproval.expires_at <= now,
            )
            .order_by(PendingApproval.created_at)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def list_remembered(
        self, conversation_id: uuid.UUID
    ) -> list[RememberedPermission]:
        stmt = select(RememberedPermission).where(
            RememberedPermission.conversation_id == conversation_id
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def add_remembered(
        self, conversation_id: uuid.UUID, tool_name: str, subject: str
    ) -> RememberedPermission | None:
        existing = await self.list_remembered(conversation_id)
        if any(
            row.tool_name == tool_name and row.subject == subject for row in existing
        ):
            return None
        row = RememberedPermission(
            id=uuid.uuid4(),
            conversation_id=conversation_id,
            tool_name=tool_name,
            subject=subject,
        )
        self._session.add(row)
        return row
