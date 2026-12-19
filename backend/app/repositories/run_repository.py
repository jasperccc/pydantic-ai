import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import case, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Run, User


@dataclass(frozen=True)
class UsageTotals:
    runs: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


class RunRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def create(
        self,
        *,
        id: uuid.UUID,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
        model: str,
        prompt_version: str = "v1",
    ) -> Run:
        run = Run(
            id=id,
            conversation_id=conversation_id,
            user_id=user_id,
            model=model,
            prompt_version=prompt_version,
            status="running",
        )
        self._session.add(run)
        return run

    async def get(self, run_id: uuid.UUID) -> Run | None:
        return await self._session.get(Run, run_id)

    async def list_by_conversation(
        self, conversation_id: uuid.UUID, limit: int = 20
    ) -> list[Run]:
        stmt = (
            select(Run)
            .where(Run.conversation_id == conversation_id)
            .order_by(Run.created_at.desc())
            .limit(limit)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def mark_running_cancelled(
        self, conversation_id: uuid.UUID, now: datetime
    ) -> None:
        """同一会话只允许一个 run：进入新 run 前，把残留的 running 标记为 cancelled（例如用户断开连接）。"""
        await self._session.execute(
            update(Run)
            .where(Run.conversation_id == conversation_id, Run.status == "running")
            .values(status="cancelled", error_code="disconnected", finished_at=now)
        )

    async def fail_running_orphans(self, now: datetime) -> int:
        """服务启动时清理上次进程遗留的 running 记录，返回受影响条数。"""
        result = await self._session.execute(
            update(Run)
            .where(Run.status == "running")
            .values(
                status="failed",
                error_code="server_restarted",
                error_message="服务重启，运行中的任务已中断，请重试",
                finished_at=now,
            )
            .returning(Run.id)
        )
        return len(list(result.scalars().all()))

    async def usage_summary(self, conversation_id: uuid.UUID) -> UsageTotals:
        row = (
            await self._session.execute(
                select(
                    func.count(Run.id),
                    func.coalesce(func.sum(Run.input_tokens), 0),
                    func.coalesce(func.sum(Run.output_tokens), 0),
                    func.coalesce(func.sum(Run.cost_usd), 0),
                ).where(Run.conversation_id == conversation_id)
            )
        ).one()
        return UsageTotals(
            runs=int(row[0] or 0),
            input_tokens=int(row[1] or 0),
            output_tokens=int(row[2] or 0),
            cost_usd=float(row[3] or 0),
        )


def _totals_tuple(row) -> dict:
    return {
        "runs": int(row[0] or 0),
        "succeeded": int(row[1] or 0),
        "input_tokens": int(row[2] or 0),
        "output_tokens": int(row[3] or 0),
        "cost_usd": float(row[4] or 0),
        "avg_duration_ms": float(row[5] or 0),
    }


def _breakdown_row(row) -> dict:
    return {
        "model": row[0] or "",
        "prompt_version": row[1] or "v1",
        "runs": int(row[2] or 0),
        "succeeded": int(row[3] or 0),
        "input_tokens": int(row[4] or 0),
        "output_tokens": int(row[5] or 0),
        "cost_usd": float(row[6] or 0),
        "avg_duration_ms": float(row[7] or 0),
        "avg_cost_usd": float(row[8] or 0),
    }


class UsageRepository:
    """用量看板聚合查询：按用户/平台统计 run 数、成功率、token、费用与耗时。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _totals_columns():
        return (
            func.count(Run.id),
            func.count(Run.id).filter(Run.status == "succeeded"),
            func.coalesce(func.sum(Run.input_tokens), 0),
            func.coalesce(func.sum(Run.output_tokens), 0),
            func.coalesce(func.sum(Run.cost_usd), 0),
            func.coalesce(func.avg(Run.duration_ms), 0),
        )

    @staticmethod
    def _breakdown_columns():
        return (
            Run.model,
            Run.prompt_version,
            func.count(Run.id),
            func.count(Run.id).filter(Run.status == "succeeded"),
            func.coalesce(func.sum(Run.input_tokens), 0),
            func.coalesce(func.sum(Run.output_tokens), 0),
            func.coalesce(func.sum(Run.cost_usd), 0),
            func.coalesce(func.avg(Run.duration_ms), 0),
            func.coalesce(
                func.avg(
                    case(
                        (Run.status == "succeeded", Run.cost_usd),
                        else_=None,
                    )
                ),
                0,
            ),
        )

    async def user_totals(self, user_id: uuid.UUID, since: datetime) -> dict:
        row = (
            await self._session.execute(
                select(*self._totals_columns()).where(
                    Run.user_id == user_id, Run.created_at >= since
                )
            )
        ).one()
        return _totals_tuple(row)

    async def user_breakdown(self, user_id: uuid.UUID, since: datetime) -> list[dict]:
        stmt = (
            select(*self._breakdown_columns())
            .where(Run.user_id == user_id, Run.created_at >= since)
            .group_by(Run.model, Run.prompt_version)
            .order_by(func.count(Run.id).desc())
        )
        return [_breakdown_row(r) for r in (await self._session.execute(stmt)).all()]

    async def user_daily(self, user_id: uuid.UUID, since: datetime) -> list[dict]:
        day = func.date_trunc("day", Run.created_at).label("day")
        stmt = (
            select(
                day,
                func.count(Run.id),
                func.coalesce(func.sum(Run.cost_usd), 0),
                func.coalesce(func.sum(Run.input_tokens + Run.output_tokens), 0),
            )
            .where(Run.user_id == user_id, Run.created_at >= since)
            .group_by(day)
            .order_by(day)
        )
        return [
            {
                "day": r[0].date().isoformat() if r[0] is not None else "",
                "runs": int(r[1] or 0),
                "cost_usd": float(r[2] or 0),
                "tokens": int(r[3] or 0),
            }
            for r in (await self._session.execute(stmt)).all()
        ]

    async def platform_totals(self, since: datetime) -> dict:
        row = (
            await self._session.execute(
                select(
                    *self._totals_columns(),
                    func.count(func.distinct(Run.user_id)),
                ).where(Run.created_at >= since)
            )
        ).one()
        totals = _totals_tuple(row)
        totals["active_users"] = int(row[6] or 0)
        return totals

    async def platform_breakdown(self, since: datetime) -> list[dict]:
        stmt = (
            select(*self._breakdown_columns())
            .where(Run.created_at >= since)
            .group_by(Run.model, Run.prompt_version)
            .order_by(func.count(Run.id).desc())
        )
        return [_breakdown_row(r) for r in (await self._session.execute(stmt)).all()]

    async def top_users(self, since: datetime, limit: int = 10) -> list[dict]:
        stmt = (
            select(
                Run.user_id,
                User.email,
                User.display_name,
                func.count(Run.id),
                func.coalesce(func.sum(Run.cost_usd), 0),
                func.coalesce(func.avg(Run.duration_ms), 0),
            )
            .join(User, User.id == Run.user_id)
            .where(Run.created_at >= since)
            .group_by(Run.user_id, User.email, User.display_name)
            .order_by(func.sum(Run.cost_usd).desc())
            .limit(limit)
        )
        return [
            {
                "user_id": str(r[0]),
                "email": r[1],
                "display_name": r[2],
                "runs": int(r[3] or 0),
                "cost_usd": float(r[4] or 0),
                "avg_duration_ms": float(r[5] or 0),
            }
            for r in (await self._session.execute(stmt)).all()
        ]
