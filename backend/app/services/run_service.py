from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime
from decimal import Decimal

from pydantic_ai.messages import UserPromptPart
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.repositories.approval_repository import ApprovalRepository
from app.repositories.audit_repository import AuditRepository
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.file_repository import FileRepository
from app.repositories.run_repository import RunRepository
from app.sandbox.refs import format_ref, ref_from_result
from app.services.approval_service import deferred_from_result, record_pending
from app.services.file_service import reconcile_outputs
from app.storage.local import LocalStorage
from app.utils.pricing import calculate_cost
from app.utils.title import DEFAULT_TITLE, derive_title

logger = logging.getLogger(__name__)


def first_user_text(result) -> str:
    for message in result.all_messages():
        for part in getattr(message, "parts", []):
            if isinstance(part, UserPromptPart):
                content = part.content
                if isinstance(content, str):
                    return content
                if isinstance(content, list):
                    texts = [
                        getattr(item, "text", "") or getattr(item, "content", "")
                        for item in content
                    ]
                    return " ".join(t for t in texts if isinstance(t, str))
    return ""


def usage_values(result, model: str) -> tuple[int, int, int, Decimal]:
    usage = result.usage()
    requests = int(getattr(usage, "requests", 0) or 0)
    input_tokens = int(getattr(usage, "input_tokens", 0) or 0)
    output_tokens = int(getattr(usage, "output_tokens", 0) or 0)
    return requests, input_tokens, output_tokens, calculate_cost(usage, model)


class RunService:
    """run 生命周期与落库。每个方法用 SessionLocal 开短事务（流结束后请求级 session 已不可用）。"""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        storage: LocalStorage,
        approval_timeout_minutes: int = 10,
    ) -> None:
        self._session_factory = session_factory
        self._storage = storage
        self._approval_timeout_minutes = approval_timeout_minutes

    async def start(
        self, conversation_id: uuid.UUID, user_id: uuid.UUID, model: str
    ) -> uuid.UUID:
        async with self._session_factory() as db:
            runs = RunRepository(db)
            await runs.mark_running_cancelled(conversation_id, datetime.now(UTC))
            run = runs.create(
                id=uuid.uuid4(),
                conversation_id=conversation_id,
                user_id=user_id,
                model=model,
            )
            run_id = run.id
            await db.commit()
            return run_id

    async def complete(
        self, run_id: uuid.UUID, conversation_id: uuid.UUID, result
    ) -> None:
        """on_complete 回调：写 runs、更新标题、对账 outputs、登记挂起的审批，同一事务提交。"""
        try:
            async with self._session_factory() as db:
                runs = RunRepository(db)
                conversations = ConversationRepository(db)
                files = FileRepository(db)
                run = await runs.get(run_id)
                if run is None:
                    return
                requests, input_tokens, output_tokens, cost = usage_values(
                    result, run.model
                )
                now = datetime.now(UTC)
                run.status = "succeeded"
                run.steps = requests
                run.input_tokens = input_tokens
                run.output_tokens = output_tokens
                run.cost_usd = cost
                run.finished_at = now
                run.duration_ms = (
                    int((now - run.created_at).total_seconds() * 1000)
                    if run.created_at
                    else None
                )

                conversation = await conversations.get(conversation_id)
                if conversation is not None:
                    conversation.last_run_at = now
                    title = derive_title(first_user_text(result))
                    if conversation.title == DEFAULT_TITLE and title:
                        conversation.title = title
                    workspace_ref = ref_from_result(result)
                    if workspace_ref is not None:
                        # 记下本轮用的容器，下一轮 / 审批续用同一个沙箱
                        conversation.workspace_ref = format_ref(workspace_ref)

                    deferred = deferred_from_result(result)
                    if deferred is not None:
                        await record_pending(
                            db,
                            conversation_id=conversation_id,
                            user_id=run.user_id,
                            deferred=deferred,
                            timeout_minutes=self._approval_timeout_minutes,
                            now=now,
                        )
                    else:
                        # 本轮正常结束：之前挂起的审批已经失效
                        await ApprovalRepository(db).supersede_pending(
                            conversation_id, now
                        )

                await reconcile_outputs(
                    db, files, self._storage, conversation_id, run_id=run_id
                )
                AuditRepository(db).record(
                    user_id=run.user_id,
                    conversation_id=conversation_id,
                    action="run.completed",
                    detail={
                        "run_id": str(run_id),
                        "model": run.model,
                        "steps": requests,
                        "input_tokens": input_tokens,
                        "output_tokens": output_tokens,
                        "cost_usd": float(cost),
                    },
                )
                await db.commit()
        except Exception:
            logger.exception("complete run failed: %s", run_id)
            await self.fail(run_id, "complete_failed")

    async def fail(
        self, run_id: uuid.UUID, error_code: str, error_message: str | None = None
    ) -> None:
        await self._finish(run_id, "failed", error_code, error_message)

    async def cancel(self, run_id: uuid.UUID) -> None:
        await self._finish(run_id, "cancelled", "cancelled", None)

    async def _finish(
        self, run_id: uuid.UUID, status: str, error_code: str, error_message: str | None
    ) -> None:
        async with self._session_factory() as db:
            runs = RunRepository(db)
            run = await runs.get(run_id)
            if run is None or run.status != "running":
                return
            now = datetime.now(UTC)
            run.status = status
            run.error_code = error_code
            run.error_message = error_message
            run.finished_at = now
            run.duration_ms = (
                int((now - run.created_at).total_seconds() * 1000)
                if run.created_at
                else None
            )
            AuditRepository(db).record(
                user_id=run.user_id,
                conversation_id=run.conversation_id,
                action=f"run.{status}",
                detail={"run_id": str(run_id), "error_code": error_code},
            )
            await db.commit()
