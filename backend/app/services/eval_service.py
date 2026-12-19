"""评测结果记录：把一次评测回归的得分、平均成本、平均耗时按版本落库，供对比与看板展示。"""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.eval_repository import EvalRepository


class EvalService:
    def __init__(self, db: AsyncSession, *, evals: EvalRepository) -> None:
        self._db = db
        self._evals = evals

    async def record(self, payload: dict) -> dict:
        row = self._evals.create(
            id=uuid.uuid4(),
            label=str(payload.get("label") or "eval")[:200],
            model=payload.get("model"),
            prompt_version=payload.get("prompt_version"),
            cases=int(payload.get("cases") or 0),
            passed=int(payload.get("passed") or 0),
            score=float(payload.get("score") or 0),
            avg_cost_usd=float(payload.get("avg_cost_usd") or 0),
            avg_duration_ms=float(payload.get("avg_duration_ms") or 0),
            details=payload.get("details") or {},
        )
        await self._db.commit()
        await self._db.refresh(row)
        return self._serialize(row)

    async def list_recent(self, limit: int = 50) -> list[dict]:
        rows = await self._evals.list_recent(limit)
        return [self._serialize(row) for row in rows]

    @staticmethod
    def _serialize(row) -> dict:
        return {
            "id": row.id,
            "label": row.label,
            "model": row.model,
            "prompt_version": row.prompt_version,
            "cases": row.cases,
            "passed": row.passed,
            "score": row.score,
            "avg_cost_usd": row.avg_cost_usd,
            "avg_duration_ms": row.avg_duration_ms,
            "details": row.details,
            "created_at": row.created_at,
        }
