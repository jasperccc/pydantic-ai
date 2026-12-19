"""审批超时回收：挂起的审批超过时限没人处理，自动拒绝并让 Agent 继续（换方案或收尾）。"""

from __future__ import annotations

import asyncio
import logging
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal

from pydantic_ai import UsageLimits
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.agents.deps import AgentDeps
from app.agents.prompts import resolve_prompt
from app.agents.registry import AgentRegistry
from app.core.exceptions import ConversationBusy
from app.harness.budget import DailyBudget
from app.harness.store import HarnessConversationHistory
from app.locks import ConversationLocks, UserRunLimiter
from app.models import PendingApproval
from app.repositories.approval_repository import ApprovalRepository
from app.repositories.audit_repository import AuditRepository
from app.repositories.conversation_repository import ConversationRepository
from app.sandbox.docker import DockerSandbox
from app.services.approval_service import build_timeout_results
from app.services.chat_service import resolve_workspace
from app.services.run_service import RunService
from app.utils.workspace import workspace_key

logger = logging.getLogger(__name__)


@dataclass
class ApprovalReapReport:
    expired_conversations: list[str] = field(default_factory=list)
    denied_calls: int = 0


class ApprovalReaper:
    """定时扫描超时的 pending 审批：会话空闲时自动续跑一轮，把超时拒绝告诉模型。"""

    def __init__(
        self,
        *,
        session_factory: async_sessionmaker[AsyncSession],
        locks: ConversationLocks,
        user_limiter: UserRunLimiter,
        agents: AgentRegistry,
        history: HarnessConversationHistory,
        runs: RunService,
        sandbox: DockerSandbox,
        budget: DailyBudget,
        request_limit: int,
        min_run_budget_usd: float = 0.01,
        interval_seconds: int = 30,
    ) -> None:
        self._session_factory = session_factory
        self._locks = locks
        self._user_limiter = user_limiter
        self._agents = agents
        self._history = history
        self._runs = runs
        self._sandbox = sandbox
        self._budget = budget
        self._request_limit = request_limit
        self._min_run_budget = Decimal(str(min_run_budget_usd))
        self._interval_seconds = interval_seconds

    async def run(self) -> None:
        while True:
            try:
                await self.reap_once()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("approval reap failed")
            await asyncio.sleep(self._interval_seconds)

    async def reap_once(self, now: datetime | None = None) -> ApprovalReapReport:
        now = now or datetime.now(UTC)
        report = ApprovalReapReport()

        async with self._session_factory() as db:
            due = await ApprovalRepository(db).list_due(now)
        if not due:
            return report

        groups: dict[uuid.UUID, list[PendingApproval]] = {}
        for row in due:
            groups.setdefault(row.conversation_id, []).append(row)

        for conversation_id, rows in groups.items():
            cid = str(conversation_id)
            if self._locks.is_locked(cid):
                continue
            try:
                denied = await self._expire_conversation(conversation_id, rows, now)
            except Exception:
                logger.exception("expire approvals failed for %s", cid)
                continue
            if denied is not None:
                report.expired_conversations.append(cid)
                report.denied_calls += denied

        return report

    async def _expire_conversation(
        self, conversation_id: uuid.UUID, due_rows: list[PendingApproval], now: datetime
    ) -> int | None:
        cid = str(conversation_id)
        try:
            await self._locks.acquire(cid)
        except ConversationBusy:
            return None
        user_key = str(due_rows[0].user_id)
        if not self._user_limiter.try_acquire(user_key, cid):
            # 用户同时运行的会话已满：这轮先不续跑，下个扫描周期再试（审批保持 pending）
            self._locks.release(cid)
            return None
        run_id: uuid.UUID | None = None
        try:
            async with self._session_factory() as db:
                conversation = await ConversationRepository(db).get(conversation_id)
                pending = await ApprovalRepository(db).list_pending(conversation_id)
            if conversation is None or conversation.status != "active":
                await self._mark_expired(due_rows, now)
                return 0
            if not pending:
                await self._mark_expired(due_rows, now)
                return 0

            user_id = conversation.user_id
            remaining = await self._budget.remaining_usd(str(user_id))
            loaded = await self._history.raw_store.load(cid, scope=str(user_id))
            if (
                loaded is None
                or loaded.deferred_tool_requests is None
                or remaining < self._min_run_budget
            ):
                # 会话历史里没有等待中的审批，或预算不足：只把挂起记录收尾，不再续跑
                await self._mark_expired(pending, now)
                return len(pending)

            prompt_version, _ = resolve_prompt(user_key)
            run_id = await self._runs.start(
                conversation_id,
                user_id,
                conversation.model,
                prompt_version=prompt_version,
            )
            agent = await self._agents.get(
                cid,
                conversation.model,
                user_id=user_key,
                workspace_key=workspace_key(
                    conversation_id, getattr(conversation, "project_id", None)
                ),
            )
            workspace = await resolve_workspace(self._sandbox, conversation)
            results = build_timeout_results(pending)
            result = await agent.run(
                deferred_tool_results=results,
                conversation=loaded,
                deps=AgentDeps(user_id=str(user_id)),
                usage_limits=UsageLimits(request_limit=self._request_limit),
                workspace=workspace,
            )
            # 先把超时审批标为 expired 并写审计，再落库本轮结果：
            # RunService.complete 会把仍在 pending 的旧审批标成 superseded，顺序反了就写不到 expired。
            await self._mark_expired(pending, now)
            await self._history.raw_store.save(result, scope=str(user_id))
            await self._runs.complete(run_id, conversation_id, result)
            return len(pending)
        except Exception as exc:
            if run_id is not None:
                try:
                    await self._runs.fail(
                        run_id, "approval_timeout_failed", str(exc)[:500]
                    )
                except Exception:
                    logger.warning("mark timed-out run failed", exc_info=True)
            try:
                await self._mark_expired(due_rows, now)
            except Exception:
                logger.warning("mark approvals expired failed", exc_info=True)
            logger.exception("auto-deny timed-out approvals failed for %s", cid)
            return None
        finally:
            self._user_limiter.release(user_key, cid)
            self._locks.release(cid)

    async def _mark_expired(self, rows: list[PendingApproval], now: datetime) -> None:
        async with self._session_factory() as db:
            repo = ApprovalRepository(db)
            audit = AuditRepository(db)
            # 重新取一次，避免把并发期间已经变成 approved/denied 的记录改回 expired
            for row in rows:
                fresh = await repo.get(row.id)
                if fresh is not None and fresh.status == "pending":
                    fresh.status = "expired"
                    fresh.decided_at = now
                    audit.record(
                        user_id=fresh.user_id,
                        conversation_id=fresh.conversation_id,
                        action="approval.expired",
                        detail={
                            "tool_call_id": fresh.tool_call_id,
                            "tool_name": fresh.tool_name,
                            "subject": fresh.subject,
                        },
                    )
            await db.commit()
