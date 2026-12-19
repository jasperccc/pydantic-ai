import uuid
from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Notification


class NotificationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def create(
        self,
        *,
        user_id: uuid.UUID,
        conversation_id: uuid.UUID | None,
        kind: str,
        title: str,
        body: str | None = None,
    ) -> Notification:
        row = Notification(
            user_id=user_id,
            conversation_id=conversation_id,
            kind=kind,
            title=title,
            body=body,
        )
        self._session.add(row)
        return row

    async def list_for_user(
        self, user_id: uuid.UUID, limit: int = 20
    ) -> list[Notification]:
        stmt = (
            select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(Notification.created_at.desc(), Notification.id.desc())
            .limit(limit)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def unread_count(self, user_id: uuid.UUID) -> int:
        stmt = select(func.count(Notification.id)).where(
            Notification.user_id == user_id, Notification.read_at.is_(None)
        )
        return int((await self._session.execute(stmt)).scalar_one() or 0)

    async def mark_read(
        self, notification_id: uuid.UUID, user_id: uuid.UUID, now: datetime
    ) -> None:
        await self._session.execute(
            update(Notification)
            .where(
                Notification.id == notification_id,
                Notification.user_id == user_id,
                Notification.read_at.is_(None),
            )
            .values(read_at=now)
        )

    async def mark_all_read(self, user_id: uuid.UUID, now: datetime) -> None:
        await self._session.execute(
            update(Notification)
            .where(Notification.user_id == user_id, Notification.read_at.is_(None))
            .values(read_at=now)
        )
