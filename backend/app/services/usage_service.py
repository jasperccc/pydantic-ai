"""用量看板：用户自己的用量/费用，以及管理员看到的平台总览。"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import User
from app.repositories.run_repository import UsageRepository


class UsageService:
    def __init__(self, db: AsyncSession, *, usage: UsageRepository) -> None:
        self._db = db
        self._usage = usage

    async def me(self, user_id: uuid.UUID, days: int = 30) -> dict:
        days = max(1, min(90, days))
        since = datetime.now(UTC) - timedelta(days=days)
        totals = await self._usage.user_totals(user_id, since)
        breakdown = await self._usage.user_breakdown(user_id, since)
        daily = await self._usage.user_daily(user_id, since)
        return {
            "days": days,
            "totals": totals,
            "breakdown": breakdown,
            "daily": daily,
            "daily_budget_usd": settings.daily_budget_usd,
        }

    async def overview(self, days: int = 30) -> dict:
        days = max(1, min(90, days))
        now = datetime.now(UTC)
        since = now - timedelta(days=days)
        totals = await self._usage.platform_totals(since)
        users_count = (await self._db.execute(select(func.count(User.id)))).scalar_one()
        totals["users"] = int(users_count or 0)
        alerts: list[str] = []
        if totals["runs"] > 0 and totals["succeeded"] / totals["runs"] < 0.7:
            alerts.append(
                f"近 {days} 天成功率仅 {totals['succeeded']}/{totals['runs']}，低于 70%"
            )
        threshold = settings.platform_daily_alert_usd
        if threshold > 0:
            today = await self._usage.platform_totals(
                now.replace(hour=0, minute=0, second=0, microsecond=0)
            )
            if today["cost_usd"] >= threshold:
                alerts.append(
                    f"今日平台费用 ${today['cost_usd']:.4f} 已达告警阈值 ${threshold}"
                )
        return {
            "days": days,
            "totals": totals,
            "breakdown": await self._usage.platform_breakdown(since),
            "top_users": await self._usage.top_users(since),
            "alerts": alerts,
        }
