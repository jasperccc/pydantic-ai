import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import EvalRun


class EvalRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def create(
        self,
        *,
        id: uuid.UUID,
        label: str,
        model: str | None,
        prompt_version: str | None,
        cases: int,
        passed: int,
        score: float,
        avg_cost_usd: float,
        avg_duration_ms: float,
        details: dict,
    ) -> EvalRun:
        row = EvalRun(
            id=id,
            label=label,
            model=model,
            prompt_version=prompt_version,
            cases=cases,
            passed=passed,
            score=score,
            avg_cost_usd=avg_cost_usd,
            avg_duration_ms=avg_duration_ms,
            details=details,
        )
        self._session.add(row)
        return row

    async def list_recent(self, limit: int = 50) -> list[EvalRun]:
        stmt = select(EvalRun).order_by(EvalRun.created_at.desc()).limit(limit)
        return list((await self._session.execute(stmt)).scalars().all())
