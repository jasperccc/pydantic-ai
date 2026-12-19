from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.notification_repository import NotificationRepository


class NotificationService:
    """站内通知：列表、未读数、标记已读。"""

    def __init__(
        self, db: AsyncSession, *, notifications: NotificationRepository
    ) -> None:
        self._db = db
        self._notifications = notifications

    async def list(self, user_id, limit: int = 20) -> dict:
        items = await self._notifications.list_for_user(user_id, limit)
        unread = await self._notifications.unread_count(user_id)
        return {"items": items, "unread": unread}

    async def mark_read(self, notification_id, user_id) -> None:
        await self._notifications.mark_read(notification_id, user_id, datetime.now(UTC))
        await self._db.commit()

    async def mark_all_read(self, user_id) -> None:
        await self._notifications.mark_all_read(user_id, datetime.now(UTC))
        await self._db.commit()
