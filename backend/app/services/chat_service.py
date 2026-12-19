from __future__ import annotations

import asyncio
import json
import logging
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Literal

from pydantic_ai import UsageLimits
from pydantic_ai.conversation import Conversation
from pydantic_ai.ui.vercel_ai import VercelAIAdapter
from pydantic_ai.workspaces import WorkspaceUnavailableError
from pydantic_ai_harness.ask_user import (
    AskUserAnswer,
    AskUserResponse,
    check_response,
)

from app.agents.deps import AgentDeps
from app.agents.prompts import resolve_prompt
from app.agents.registry import AgentRegistry
from app.core.exceptions import (
    AppError,
    BudgetExhausted,
    CheckpointNotFound,
    ConversationNotFound,
    ErrorCode,
    QuestionNotFound,
    RunStartFailed,
)
from app.harness.budget import DailyBudget
from app.harness.store import HarnessConversationHistory
from app.locks import ConversationLocks, UserRunLimiter
from app.repositories.conversation_repository import ConversationRepository
from app.sandbox.docker import DockerSandbox
from app.sandbox.refs import parse_ref
from app.services.approval_service import ApprovalAnswer, ApprovalService
from app.services.ask_user import AskUserBroker, serialize_request
from app.services.checkpoints import DEFAULT_RESUME_PROMPT, load_checkpoint
from app.services.run_hub import RunHub
from app.services.run_service import RunService
from app.utils.workspace import workspace_key

if TYPE_CHECKING:
    from pydantic_ai import Agent, DeferredToolResults
    from pydantic_ai.messages import WorkspaceRef

logger = logging.getLogger(__name__)


async def resolve_workspace(
    sandbox: DockerSandbox, conversation, project_ref: str | None = None
) -> WorkspaceRef | Literal["new"]:
    """解析会话该用的沙箱：旧容器还在就挂回去，否则传 'new' 让 DockerContainer 新建。

    不能传 None：None 会沿用历史消息里的旧 workspace_ref，挂到已不存在的容器上。
    加入项目的会话共享项目容器：自己的 ref 为空时沿用同项目其他会话的 ref。
    """
    ref = parse_ref(conversation.workspace_ref) or parse_ref(project_ref)
    if ref is not None and await sandbox.available(ref):
        return ref
    if ref is not None:
        logger.info(
            "sandbox %s for conversation %s is gone, creating a new one",
            ref.id,
            conversation.id,
        )
    return "new"


def extract_last_user_text(raw_body: bytes) -> str:
    """取本轮用户输入的文字，用于页面刷新后重连时补回还没落库的用户消息。"""
    try:
        run_input = VercelAIAdapter.build_run_input(raw_body)
    except ValueError:
        return ""
    for message in reversed(getattr(run_input, "messages", None) or []):
        if getattr(message, "role", None) != "user":
            continue
        texts = [
            getattr(part, "text", "") or ""
            for part in getattr(message, "parts", None) or []
            if getattr(part, "type", None) == "text"
        ]
        text = "\n".join(t for t in texts if t).strip()
        if text:
            return text[:4000]
    return ""


def error_chunk(message: str) -> bytes:
    """AI SDK 数据流协议里的 error 分片，给已经连着的客户端一个可读的失败原因。"""
    payload = json.dumps({"type": "error", "errorText": message}, ensure_ascii=False)
    return f"data: {payload}\n\n".encode()


def is_sandbox_error(exc: BaseException) -> bool:
    """异常链里是否有沙箱不可用错误（容器被杀/退出/连不上）。"""
    stack: list[BaseException] = [exc]
    seen: set[int] = set()
    while stack:
        current = stack.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        if isinstance(current, WorkspaceUnavailableError):
            return True
        if "WorkspaceUnavailable" in type(current).__name__:
            return True
        stack.extend(getattr(current, "exceptions", None) or [])
        if current.__cause__ is not None:
            stack.append(current.__cause__)
        if current.__context__ is not None:
            stack.append(current.__context__)
    return False


@dataclass
class RunSession:
    """一次对话请求的上下文：锁已持有、名额已排上、run 已创建、agent 已就绪。"""

    conversation_id: uuid.UUID
    user_id: uuid.UUID
    run_id: uuid.UUID
    agent: Agent
    conversation_store: Any
    deps: AgentDeps
    # 传给 run_stream(workspace=...)：旧容器 ref，或 'new'（新建，别从历史消息里带回旧 ref）
    workspace: WorkspaceRef | Literal["new"] = "new"
    queued: bool = False
    # 从检查点继续时带着历史消息，此时不走 conversation_store（adapter 不允许两者同时传）
    message_history: list[Any] | None = None


class ChatService:
    """对话用例编排：会话锁 → 排名额 → 建 run → 取 agent → 后台执行 → 事件进 RunHub。"""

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
        hub: RunHub,
        request_limit: int,
        min_run_budget_usd: float = 0.01,
        step_store: Any | None = None,
        ask_broker: AskUserBroker | None = None,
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
        self._hub = hub
        self._request_limit = request_limit
        self._min_run_budget = Decimal(str(min_run_budget_usd))
        self._step_store = step_store
        self._ask_broker = ask_broker

    @property
    def request_limit(self) -> int:
        return self._request_limit

    @property
    def hub(self) -> RunHub:
        return self._hub

    async def begin(self, conversation_id: uuid.UUID, user_id: uuid.UUID) -> RunSession:
        conversation = await self._conversations.get_for_user(conversation_id, user_id)
        if conversation is None:
            raise ConversationNotFound()
        cid = str(conversation_id)
        user_key = str(user_id)
        await self._locks.acquire(cid)  # 忙时抛 ConversationBusy
        run_id: uuid.UUID | None = None
        queued = False
        try:
            # 有名额直接运行；名额满则进入队列（position >= 1）；队列也满抛 429
            position = self._user_limiter.enqueue(user_key, cid)
            queued = position > 0
            remaining = await self._budget.remaining_usd(user_key)
            if remaining < self._min_run_budget:
                raise BudgetExhausted(float(self._budget.budget_usd), float(remaining))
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
            project_ref = await self._project_workspace_ref(conversation)
            workspace = await resolve_workspace(
                self._sandbox, conversation, project_ref
            )
        except BaseException as exc:
            if run_id is not None:
                await self._runs.fail(run_id, "request_error", str(exc)[:500])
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
            queued=queued,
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

    async def launch(
        self, session: RunSession, raw_body: bytes, answers: list[ApprovalAnswer]
    ) -> str:
        """处理审批答复 → 登记 RunHub → 起后台任务真正跑 agent。返回 run_id。"""
        deferred = await self.prepare_approvals(session, answers)
        run = self._hub.create(
            run_id=str(session.run_id),
            conversation_id=str(session.conversation_id),
            user_id=str(session.user_id),
            queued=session.queued,
            user_text=extract_last_user_text(raw_body),
        )
        run.task = asyncio.create_task(self._run_task(session, raw_body, deferred))
        return run.run_id

    async def _run_task(
        self, session: RunSession, raw_body: bytes, deferred: DeferredToolResults | None
    ) -> None:
        """后台执行一次 run：排队等待 → 跑 agent 流 → SSE 分片写进 RunHub → 收尾。"""
        run_id = str(session.run_id)
        cid = str(session.conversation_id)
        user_key = str(session.user_id)
        hub = self._hub
        active = hub.get(run_id)
        assert active is not None
        completed = False
        cancelled = False
        try:
            if session.queued:
                got_turn = await self._user_limiter.wait_turn(
                    user_key, cid, active.cancel_event
                )
                if not got_turn:
                    await self._runs.cancel(session.run_id)
                    hub.finish(run_id, "cancelled")
                    return
                hub.set_status(run_id, "running")

            resuming = session.message_history is not None
            adapter = VercelAIAdapter(
                agent=session.agent,
                run_input=VercelAIAdapter.build_run_input(raw_body),
                accept="text/event-stream",
                sdk_version=6,
                conversation_store=None if resuming else session.conversation_store,
                conversation_scope=user_key,
            )

            async def on_complete(result) -> None:
                nonlocal completed
                await self.complete(session, result)
                completed = True

            async def on_cancel(exc) -> None:
                nonlocal cancelled
                cancelled = True
                await self._on_cancel(session, exc)

            run_kwargs: dict[str, Any] = {
                "deps": session.deps,
                "conversation_id": cid,
                "user_id": user_key,
                # 用我们的 run id 作为 pydantic-ai 的 run_id，检查点记录里的 run_id 就能直接对上 runs 表
                "run_id": run_id,
                "workspace": session.workspace,  # 旧容器 ref 就挂回去，否则 'new' 由 DockerContainer 新建
                "deferred_tool_results": deferred,  # 带审批人/“总是允许”元数据的审批答复
                "usage_limits": UsageLimits(request_limit=self._request_limit),
                "cancellation_token": active.token,
                "on_complete": on_complete,
                "on_cancel": on_cancel,
            }
            if resuming:
                run_kwargs["message_history"] = session.message_history
            stream = adapter.run_stream(**run_kwargs)
            async for chunk in adapter.encode_stream(stream):
                hub.publish(run_id, chunk)

            if cancelled:
                hub.finish(run_id, "cancelled")
            elif completed:
                hub.finish(run_id, "succeeded")
            else:
                await self._runs.fail(session.run_id, "stream_ended")
                hub.finish(run_id, "failed")
        except asyncio.CancelledError:
            try:
                await self._runs.cancel(session.run_id)
            except Exception:
                logger.warning("cancel run failed on task cancel", exc_info=True)
            hub.finish(run_id, "cancelled")
            raise
        except Exception as exc:
            logger.exception("run task failed: %s", run_id)
            if is_sandbox_error(exc):
                code = "sandbox_unavailable"
                message = "沙箱容器不可用，任务已中断。可在新沙箱中重试。"
                try:
                    await self._runs.clear_workspace_ref(session.conversation_id)
                except Exception:
                    logger.warning("clear workspace_ref failed", exc_info=True)
                if hub.get(run_id) is not None and hub.get(run_id).active:
                    hub.publish(run_id, error_chunk(message))
            else:
                code = "stream_error"
                message = str(exc)[:500]
                if hub.get(run_id) is not None and hub.get(run_id).active:
                    hub.publish(run_id, error_chunk("运行出错了，请稍后重试"))
            try:
                await self._runs.fail(session.run_id, code, message)
            except Exception:
                logger.warning("mark run failed error", exc_info=True)
            hub.finish(run_id, "failed")
        finally:
            if self._ask_broker is not None:
                self._ask_broker.cancel(cid)
            self._release(session)

    async def _on_cancel(self, session: RunSession, exc) -> None:
        """用户主动取消：保存已完成的部分消息与用量，再把 run 标为 cancelled。"""
        try:
            await self._save_cancelled_messages(session, exc)
        except Exception:
            logger.warning(
                "save cancelled messages failed for %s",
                session.conversation_id,
                exc_info=True,
            )
        try:
            await self._runs.cancel(session.run_id, usage=getattr(exc, "usage", None))
        except Exception:
            logger.warning(
                "mark run cancelled failed: %s", session.run_id, exc_info=True
            )

    async def _save_cancelled_messages(self, session: RunSession, exc) -> None:
        store = session.conversation_store
        messages = list(exc.all_messages())
        if not messages:
            return
        cid = str(session.conversation_id)
        scope = str(session.user_id)
        loaded = await store.load(cid, scope=scope)
        conversation = Conversation(
            messages=messages,
            usage=exc.usage,
            conversation_id=cid,
            revision=getattr(loaded, "revision", None) if loaded is not None else None,
            new_message_index=exc.new_message_index,
        )
        await store.save(conversation, scope=scope)

    async def complete(self, run: RunSession, result) -> None:
        if run.message_history is not None:
            await self._save_resumed_messages(run, result)
        await self._runs.complete(run.run_id, run.conversation_id, result)

    async def _save_resumed_messages(self, session: RunSession, result) -> None:
        """从检查点继续的 run 没走 conversation_store，结束后把整段历史（含恢复的部分）追加回会话存储。"""
        store = session.conversation_store
        cid = str(session.conversation_id)
        scope = str(session.user_id)
        loaded = await store.load(cid, scope=scope)
        conversation = Conversation(
            messages=list(result.all_messages()),
            usage=result.usage(),
            conversation_id=cid,
            revision=getattr(loaded, "revision", None) if loaded is not None else None,
            new_message_index=None,
        )
        await store.save(conversation, scope=scope)

    async def resume(
        self,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
        run_id: uuid.UUID | None = None,
        prompt: str | None = None,
    ) -> str:
        """从某个 run 的检查点继续执行（失败重试 / 沙箱换新后继续），返回新 run_id。"""
        conversation = await self._conversations.get_for_user(conversation_id, user_id)
        if conversation is None:
            raise ConversationNotFound()
        if self._step_store is None:
            raise CheckpointNotFound()
        if run_id is not None:
            source = await self._runs.get(run_id)
            if source is None or source.conversation_id != conversation_id:
                raise CheckpointNotFound()
            target_run_id = str(run_id)
        else:
            latest = await self._runs.latest(conversation_id)
            if latest is None:
                raise CheckpointNotFound()
            target_run_id = str(latest.id)
        history = await load_checkpoint(self._step_store, target_run_id)

        cid = str(conversation_id)
        user_key = str(user_id)
        await self._locks.acquire(cid)
        new_run_id: uuid.UUID | None = None
        queued = False
        try:
            position = self._user_limiter.enqueue(user_key, cid)
            queued = position > 0
            remaining = await self._budget.remaining_usd(user_key)
            if remaining < self._min_run_budget:
                raise BudgetExhausted(float(self._budget.budget_usd), float(remaining))
            prompt_version, _ = resolve_prompt(user_key)
            new_run_id = await self._runs.start(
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
            project_ref = await self._project_workspace_ref(conversation)
            workspace = await resolve_workspace(
                self._sandbox, conversation, project_ref
            )
        except BaseException as exc:
            if new_run_id is not None:
                await self._runs.fail(new_run_id, "request_error", str(exc)[:500])
            self._user_limiter.release(user_key, cid)
            self._locks.release(cid)
            if isinstance(exc, AppError):
                raise
            logger.exception("failed to start resume run for %s", conversation_id)
            raise RunStartFailed() from exc

        assert new_run_id is not None
        prompt_text = (prompt or "").strip() or DEFAULT_RESUME_PROMPT
        raw_body = json.dumps(
            {
                "id": cid,
                "messages": [
                    {
                        "id": f"resume-{new_run_id}",
                        "role": "user",
                        "parts": [{"type": "text", "text": prompt_text}],
                    }
                ],
                "trigger": "submit-message",
            }
        ).encode()
        session = RunSession(
            conversation_id=conversation_id,
            user_id=user_id,
            run_id=new_run_id,
            agent=agent,
            conversation_store=self._history.raw_store,
            deps=AgentDeps(user_id=user_key),
            workspace=workspace,
            queued=queued,
            message_history=history,
        )
        return await self.launch(session, raw_body, [])

    async def _project_workspace_ref(self, conversation) -> str | None:
        project_id = getattr(conversation, "project_id", None)
        if project_id is None:
            return None
        finder = getattr(self._conversations, "find_project_workspace_ref", None)
        if finder is None:
            return None
        return await finder(project_id)

    def _release(self, run: RunSession) -> None:
        cid = str(run.conversation_id)
        self._user_limiter.release(str(run.user_id), cid)
        self._locks.release(cid)

    async def abort(self, run: RunSession, error_message: str | None = None) -> None:
        try:
            await self._runs.fail(run.run_id, "request_error", error_message)
        finally:
            self._release(run)

    async def run_state(
        self, conversation_id: uuid.UUID, user_id: uuid.UUID
    ) -> dict[str, Any]:
        """给前端轮询用：当前会话有没有在跑/在排队，排队位次，或最近一次 run 的结果。"""
        conversation = await self._conversations.get_for_user(conversation_id, user_id)
        if conversation is None:
            raise ConversationNotFound()
        cid = str(conversation_id)
        run = self._hub.latest_for_conversation(cid)
        if run is not None:
            position = (
                self._user_limiter.queue_position(str(user_id), cid)
                if run.active
                else None
            )
            pending_question = None
            if run.active and self._ask_broker is not None:
                request = self._ask_broker.pending_for(cid)
                if request is not None:
                    pending_question = serialize_request(request)
            return {
                "active": run.active,
                "run_id": run.run_id,
                "status": run.status,
                "started_at": run.started_at,
                "last_activity_at": run.last_activity_at,
                "tool_calls": run.tool_calls,
                "text_chars": run.text_chars,
                "queue_position": position if position and position > 0 else None,
                "pending_user_text": run.user_text or None,
                "pending_question": pending_question,
                "error_code": None,
                "error_message": None,
            }
        latest = await self._runs.latest(conversation_id)
        if latest is None:
            return {
                "active": False,
                "run_id": None,
                "status": None,
                "started_at": None,
                "last_activity_at": None,
                "tool_calls": 0,
                "text_chars": 0,
                "queue_position": None,
                "pending_user_text": None,
                "pending_question": None,
                "error_code": None,
                "error_message": None,
            }
        return {
            "active": False,
            "run_id": str(latest.id),
            "status": latest.status,
            "started_at": latest.created_at,
            "last_activity_at": latest.finished_at or latest.created_at,
            "tool_calls": 0,
            "text_chars": 0,
            "queue_position": None,
            "pending_user_text": None,
            "pending_question": None,
            "error_code": latest.error_code,
            "error_message": latest.error_message,
        }

    async def subscribe_active(
        self, conversation_id: uuid.UUID, user_id: uuid.UUID, after: int = 0
    ) -> AsyncIterator[bytes] | None:
        conversation = await self._conversations.get_for_user(conversation_id, user_id)
        if conversation is None:
            raise ConversationNotFound()
        run = self._hub.active_for_conversation(str(conversation_id))
        if run is None:
            return None
        return self._hub.subscribe(run.run_id, after)

    async def cancel_active(
        self, conversation_id: uuid.UUID, user_id: uuid.UUID
    ) -> bool:
        conversation = await self._conversations.get_for_user(conversation_id, user_id)
        if conversation is None:
            raise ConversationNotFound()
        cid = str(conversation_id)
        cancelled = self._hub.cancel(cid) is not None
        if cancelled and self._ask_broker is not None:
            self._ask_broker.cancel(cid)
        return cancelled

    async def answer_question(
        self,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
        *,
        request_id: str | None,
        answers: list[dict[str, Any]],
        cancelled: bool,
    ) -> bool:
        """前端提交 AskUser 选择题的答案：校验后唤醒等待中的工具，run 继续执行。"""
        conversation = await self._conversations.get_for_user(conversation_id, user_id)
        if conversation is None:
            raise ConversationNotFound()
        if self._ask_broker is None:
            raise QuestionNotFound()
        cid = str(conversation_id)
        request = self._ask_broker.pending_for(cid)
        if request is None or (request_id and request.id != request_id):
            raise QuestionNotFound()
        if cancelled:
            response = AskUserResponse(cancelled=True)
        else:
            items = []
            for item in answers:
                selected = tuple(item.get("selected") or ())
                custom = (item.get("custom_answer") or "").strip() or None
                items.append(
                    AskUserAnswer(
                        header=str(item.get("header") or ""),
                        selected=selected,
                        custom_answer=custom,
                    )
                )
            response = AskUserResponse(answers=tuple(items))
            try:
                check_response(request, response)
            except ValueError as exc:
                raise AppError(
                    ErrorCode.VALIDATION_ERROR, f"回答不符合问题要求：{exc}", 400
                ) from exc
        if not self._ask_broker.answer(cid, request_id, response):
            raise QuestionNotFound()
        return True
