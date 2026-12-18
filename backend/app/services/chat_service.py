from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Literal

from app.agents.deps import AgentDeps
from app.agents.registry import AgentRegistry
from app.core.exceptions import (
    AppError,
    BudgetExhausted,
    ConversationNotFound,
    RunStartFailed,
)
from app.harness.budget import DailyBudget
from app.harness.store import HarnessConversationHistory
from app.locks import ConversationLocks, UserRunLimiter
from app.repositories.conversation_repository import ConversationRepository
from app.sandbox.docker import DockerSandbox
from app.sandbox.refs import parse_ref
from app.services.approval_service import ApprovalAnswer, ApprovalService
from app.services.run_service import RunService

if TYPE_CHECKING:
    from pydantic_ai import Agent, DeferredToolResults
    from pydantic_ai.messages import WorkspaceRef

logger = logging.getLogger(__name__)


async def resolve_workspace(
    sandbox: DockerSandbox, conversation
) -> WorkspaceRef | Literal["new"]:
    """解析会话该用的沙箱：旧容器还在就挂回去，否则传 'new' 让 DockerContainer 新建。

    不能传 None：None 会沿用历史消息里的旧 workspace_ref，挂到已不存在的容器上。
    """
    ref = parse_ref(conversation.workspace_ref)
    if ref is not None and await sandbox.available(ref):
        return ref
    if ref is not None:
        logger.info(
            "sandbox %s for conversation %s is gone, creating a new one",
            ref.id,
            conversation.id,
        )
    return "new"


@dataclass
class RunSession:
    """一次对话请求的上下文：锁已持有、run 已创建、agent 已就绪。"""

    conversation_id: uuid.UUID
    user_id: uuid.UUID
    run_id: uuid.UUID
    agent: Agent
    conversation_store: Any
    deps: AgentDeps
    # 传给 dispatch_request(workspace=...)：旧容器 ref，或 'new'（新建，别从历史消息里带回旧 ref）
    workspace: WorkspaceRef | Literal["new"] = "new"


class ChatService:
    """对话用例编排：会话锁 → 建 run → 取 agent；流结束后回写状态并释放锁。"""

    def __init__(
        self,
        *,
        conversations: ConversationRepository,
        locks: ConversationLocks,
        user_limiter: UserRunLimiter,
        agents: AgentRegistry,
        history: HarnessConversationHistory,
        runs: RunService,
        budget: DailyBudget,
        sandbox: DockerSandbox,
        approvals: ApprovalService,
        request_limit: int,
        min_run_budget_usd: float = 0.01,
    ) -> None:
        self._conversations = conversations
        self._locks = locks
        self._user_limiter = user_limiter
        self._agents = agents
        self._history = history
        self._runs = runs
        self._budget = budget
        self._sandbox = sandbox
        self._approvals = approvals
        self._request_limit = request_limit
        self._min_run_budget = Decimal(str(min_run_budget_usd))

    @property
    def request_limit(self) -> int:
        return self._request_limit

    async def begin(self, conversation_id: uuid.UUID, user_id: uuid.UUID) -> RunSession:
        conversation = await self._conversations.get_for_user(conversation_id, user_id)
        if conversation is None:
            raise ConversationNotFound()
        cid = str(conversation_id)
        user_key = str(user_id)
        await self._locks.acquire(cid)  # 忙时抛 ConversationBusy
        run_id: uuid.UUID | None = None
        slot_acquired = False
        try:
            self._user_limiter.acquire(user_key, cid)  # 超出每用户并发上限抛 429
            slot_acquired = True
            remaining = await self._budget.remaining_usd(user_key)
            if remaining < self._min_run_budget:
                raise BudgetExhausted(float(self._budget.budget_usd), float(remaining))
            run_id = await self._runs.start(
                conversation_id, user_id, conversation.model
            )
            agent = await self._agents.get(cid, conversation.model)
            workspace = await resolve_workspace(self._sandbox, conversation)
        except BaseException as exc:
            if run_id is not None:
                await self._runs.fail(run_id, "request_error", str(exc)[:500])
            if slot_acquired:
                self._user_limiter.release(user_key, cid)
            self._locks.release(cid)
            if isinstance(exc, AppError):
                raise
            logger.exception("failed to start run for %s", conversation_id)
            raise RunStartFailed() from exc
        assert run_id is not None
        return RunSession(
            conversation_id=conversation_id,
            user_id=user_id,
            run_id=run_id,
            agent=agent,
            conversation_store=self._history.raw_store,
            deps=AgentDeps(user_id=str(user_id)),
            workspace=workspace,
        )

    async def prepare_approvals(
        self, run: RunSession, answers: list[ApprovalAnswer]
    ) -> DeferredToolResults | None:
        """处理审批答复：落库、更新会话内记住的权限，返回带审批人元数据的结果。"""
        if not answers:
            await self._approvals.supersede_pending(run.conversation_id)
            return None
        results, remembered = await self._approvals.prepare_results(
            run.conversation_id, run.user_id, answers
        )
        for entry in remembered:
            self._agents.remember(str(run.conversation_id), entry)
        return results

    async def complete(self, run: RunSession, result) -> None:
        await self._runs.complete(run.run_id, run.conversation_id, result)

    def _release(self, run: RunSession) -> None:
        cid = str(run.conversation_id)
        self._user_limiter.release(str(run.user_id), cid)
        self._locks.release(cid)

    async def abort(self, run: RunSession, error_message: str | None = None) -> None:
        try:
            await self._runs.fail(run.run_id, "request_error", error_message)
        finally:
            self._release(run)

    async def wrap_stream(
        self, run: RunSession, iterator: AsyncIterator[bytes]
    ) -> AsyncIterator[bytes]:
        completed_normally = False
        try:
            async for chunk in iterator:
                yield chunk
            completed_normally = True
        except asyncio.CancelledError:
            # 先释放锁再做落库，避免客户端断开后立刻重连/审批时被误判为会话忙
            self._release(run)
            await self._runs.cancel(run.run_id)
            raise
        except GeneratorExit:
            self._release(run)
            try:
                await self._runs.cancel(run.run_id)
            except Exception:
                logger.warning("cancel run failed on disconnect", exc_info=True)
            raise
        except Exception:
            self._release(run)
            logger.exception("chat stream failed")
            await self._runs.fail(run.run_id, "stream_error")
            raise
        finally:
            self._release(run)
            if completed_normally:
                # on_complete 已在流结束前执行；若 run 仍是 running 说明流异常结束，按失败处理
                try:
                    await self._runs.fail(run.run_id, "stream_ended")
                except Exception:
                    logger.warning("finalize run failed", exc_info=True)
