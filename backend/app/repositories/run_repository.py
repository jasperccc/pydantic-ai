import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Run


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
    ) -> Run:
        run = Run(
            id=id,
            conversation_id=conversation_id,
            user_id=user_id,
            model=model,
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
