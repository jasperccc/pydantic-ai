import logging
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from genai_prices import calc_price
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import SessionLocal
from app.models import Conversation, Run
from app.services import conversation_service, file_service

logger = logging.getLogger(__name__)


async def mark_stale_runs(session: AsyncSession, conversation_id: uuid.UUID) -> None:
    """同一会话只允许一个 run：进入新 run 前，把残留的 running 标记为 cancelled（例如用户断开连接）。"""
    await session.execute(
        update(Run)
        .where(Run.conversation_id == conversation_id, Run.status == "running")
        .values(status="cancelled", error_code="disconnected", finished_at=datetime.now(timezone.utc))
    )
    await session.commit()


async def create_run(session: AsyncSession, conversation_id: uuid.UUID, user_id: uuid.UUID, model: str) -> uuid.UUID:
    run = Run(id=uuid.uuid4(), conversation_id=conversation_id, user_id=user_id, model=model, status="running")
    session.add(run)
    await session.commit()
    return run.id


def _first_user_text(result) -> str:
    for msg in result.all_messages():
        for part in getattr(msg, "parts", []):
            if type(part).__name__ == "UserPromptPart":
                content = getattr(part, "content", "")
                if isinstance(content, str):
                    return content
                if isinstance(content, list):
                    texts = [getattr(item, "text", "") or getattr(item, "content", "") for item in content]
                    return " ".join(t for t in texts if isinstance(t, str))
    return ""


def _usage_values(result, model: str) -> tuple[int, int, int, Decimal]:
    usage = result.usage()
    requests = int(getattr(usage, "requests", 0) or 0)
    input_tokens = int(getattr(usage, "input_tokens", 0) or 0)
    output_tokens = int(getattr(usage, "output_tokens", 0) or 0)
    cost = Decimal("0")
    try:
        provider_id, _, model_name = model.partition(":")
        price = calc_price(usage, model_name or model, provider_id=provider_id or "deepseek")
        cost = Decimal(str(price.total_price))
    except Exception:
        logger.warning("price calculation failed for model %s", model, exc_info=True)
    return requests, input_tokens, output_tokens, cost


async def complete_run(run_id: uuid.UUID, conversation_id: uuid.UUID, result) -> None:
    """on_complete 回调：写 runs、更新标题、扫描 outputs。"""
    async with SessionLocal() as session:
        run = await session.get(Run, run_id)
        if run is None:
            return
        requests, input_tokens, output_tokens, cost = _usage_values(result, run.model)
        now = datetime.now(timezone.utc)
        duration_ms = int((now - run.created_at).total_seconds() * 1000) if run.created_at else None

        run.status = "succeeded"
        run.steps = requests
        run.input_tokens = input_tokens
        run.output_tokens = output_tokens
        run.cost_usd = cost
        run.duration_ms = duration_ms
        run.finished_at = now

        conv = await session.get(Conversation, conversation_id)
        if conv is not None:
            conv.last_run_at = now
            conversation_service.set_title_from_prompt(conv, _first_user_text(result))
        await session.commit()
        await file_service.scan_outputs(session, conversation_id, run_id=run_id)


async def _update_run(run_id: uuid.UUID, *, status: str, error_code: str | None = None, error_message: str | None = None) -> None:
    async with SessionLocal() as session:
        run = await session.get(Run, run_id)
        if run is None or run.status != "running":
            return
        now = datetime.now(timezone.utc)
        run.status = status
        run.error_code = error_code
        run.error_message = error_message
        run.finished_at = now
        run.duration_ms = int((now - run.created_at).total_seconds() * 1000) if run.created_at else None
        await session.commit()


async def fail_run(run_id: uuid.UUID, error_code: str, error_message: str | None = None) -> None:
    await _update_run(run_id, status="failed", error_code=error_code, error_message=error_message)


async def cancel_run(run_id: uuid.UUID) -> None:
    await _update_run(run_id, status="cancelled", error_code="cancelled")


async def list_runs(session: AsyncSession, conversation_id: uuid.UUID, limit: int = 20) -> list[Run]:
    stmt = select(Run).where(Run.conversation_id == conversation_id).order_by(Run.created_at.desc()).limit(limit)
    return list((await session.execute(stmt)).scalars().all())
