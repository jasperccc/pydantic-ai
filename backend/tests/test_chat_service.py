import asyncio
import uuid
from decimal import Decimal

import pytest
from pydantic_ai.messages import WorkspaceRef

from app.core.exceptions import (
    BudgetExhausted,
    ConcurrencyLimitExceeded,
    ConversationBusy,
    ConversationNotFound,
    RunStartFailed,
)
from app.locks import ConversationLocks, UserRunLimiter
from app.services.chat_service import ChatService
from app.services.run_hub import RunHub
from tests.fakes import FakeAgents, FakeApprovals, FakeConversationRepo, FakeHistory

USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


class FakeBudget:
    def __init__(
        self, remaining: Decimal = Decimal("1.0"), budget: Decimal = Decimal("2.0")
    ):
        self.remaining = remaining
        self.budget_usd = budget

    async def remaining_usd(self, user_id) -> Decimal:
        return self.remaining


class FakeRuns:
    def __init__(self):
        self.started = []
        self.completed = []
        self.failed = []
        self.cancelled = []

    async def start(self, conversation_id, user_id, model, prompt_version="v1"):
        run_id = uuid.uuid4()
        self.started.append((conversation_id, model))
        return run_id

    async def complete(self, run_id, conversation_id, result):
        self.completed.append(run_id)

    async def fail(self, run_id, error_code, error_message=None):
        self.failed.append((run_id, error_code))

    async def cancel(self, run_id, usage=None):
        self.cancelled.append(run_id)

    async def latest(self, conversation_id):
        return None


class FakeSandbox:
    def __init__(self, available=True):
        self.is_available = available
        self.checked = []

    async def available(self, ref):
        self.checked.append(ref.id)
        return self.is_available


@pytest.fixture
def env():
    conversations = FakeConversationRepo()
    conversation = conversations.create(
        id=uuid.uuid4(),
        user_id=USER_ID,
        title="新会话",
        model="deepseek:deepseek-v4-pro",
        workspace_ref=None,
    )
    locks = ConversationLocks()
    user_limiter = UserRunLimiter(3)
    agents = FakeAgents()
    history = FakeHistory()
    runs = FakeRuns()
    budget = FakeBudget()
    sandbox = FakeSandbox()
    approvals = FakeApprovals()
    hub = RunHub()
    service = ChatService(
        conversations=conversations,
        locks=locks,
        user_limiter=user_limiter,
        agents=agents,
        history=history,
        runs=runs,
        budget=budget,
        sandbox=sandbox,
        approvals=approvals,
        hub=hub,
        request_limit=200,
    )
    return (
        conversations,
        conversation,
        locks,
        agents,
        history,
        runs,
        service,
        budget,
        sandbox,
        approvals,
        user_limiter,
        hub,
    )


@pytest.mark.asyncio
async def test_begin_locks_conversation_and_creates_run(env):
    _, conversation, locks, _, history, runs, service, _, sandbox, _, _, _ = env
    session = await service.begin(conversation.id, USER_ID)
    assert session.conversation_id == conversation.id
    assert session.agent is not None
    assert session.conversation_store is history.raw_store
    assert session.workspace == "new"
    assert session.queued is False
    assert sandbox.checked == []
    assert len(runs.started) == 1
    assert str(conversation.id) in locks._locks

    with pytest.raises(ConversationBusy):
        await service.begin(conversation.id, USER_ID)
    with pytest.raises(ConversationNotFound):
        await service.begin(conversation.id, uuid.uuid4())
    assert locks.is_locked(str(conversation.id))
    assert len(runs.started) == 1


@pytest.mark.asyncio
async def test_begin_passes_workspace_ref_when_container_available(env):
    _, conversation, _, _, _, _, service, _, sandbox, _, _, _ = env
    conversation.workspace_ref = "docker:pydantic-ai-abc123"

    session = await service.begin(conversation.id, USER_ID)

    assert sandbox.checked == ["pydantic-ai-abc123"]
    assert session.workspace == WorkspaceRef(provider="docker", id="pydantic-ai-abc123")


@pytest.mark.asyncio
async def test_begin_drops_workspace_ref_when_container_is_gone(env):
    _, conversation, _, _, _, _, service, _, sandbox, _, _, _ = env
    conversation.workspace_ref = "docker:pydantic-ai-abc123"
    sandbox.is_available = False

    session = await service.begin(conversation.id, USER_ID)

    assert sandbox.checked == ["pydantic-ai-abc123"]
    assert session.workspace == "new"


@pytest.mark.asyncio
async def test_begin_ignores_legacy_workspace_ref(env):
    _, conversation, _, _, _, _, service, _, sandbox, _, _, _ = env
    conversation.workspace_ref = str(conversation.id)

    session = await service.begin(conversation.id, USER_ID)

    assert sandbox.checked == []
    assert session.workspace == "new"


@pytest.mark.asyncio
async def test_begin_missing_conversation(env):
    _, _, _, _, _, _, service, _, _, _, _, _ = env
    with pytest.raises(ConversationNotFound):
        await service.begin(uuid.uuid4(), USER_ID)


@pytest.mark.asyncio
async def test_begin_rejects_when_budget_exhausted(env):
    _, conversation, locks, _, _, runs, service, budget, _, _, limiter, _ = env
    budget.remaining = Decimal("0.001")
    with pytest.raises(BudgetExhausted) as exc_info:
        await service.begin(conversation.id, USER_ID)
    assert exc_info.value.status_code == 429
    assert "今日预算不足" in exc_info.value.message
    assert runs.started == []
    assert str(conversation.id) not in locks._locks
    assert limiter.queue_position(str(USER_ID), str(conversation.id)) is None


@pytest.mark.asyncio
async def test_begin_releases_lock_and_fails_run_when_agent_fails(env):
    _, conversation, locks, agents, _, runs, service, _, _, _, limiter, _ = env
    agents.fail = True
    with pytest.raises(RunStartFailed):
        await service.begin(conversation.id, USER_ID)
    assert runs.failed and runs.failed[0][1] == "request_error"
    assert str(conversation.id) not in locks._locks
    assert limiter.active(str(USER_ID)) == 0


@pytest.mark.asyncio
async def test_abort_fails_run_and_releases_lock(env):
    _, conversation, locks, _, _, runs, service, _, _, _, limiter, _ = env
    session = await service.begin(conversation.id, USER_ID)
    await service.abort(session, "boom")
    assert runs.failed == [(session.run_id, "request_error")]
    assert str(conversation.id) not in locks._locks
    assert limiter.active(str(USER_ID)) == 0


@pytest.mark.asyncio
async def test_begin_queues_when_user_slots_are_full(env):
    _, conversation, locks, _, _, runs, service, _, _, _, limiter, _ = env
    for i in range(limiter.max_runs):
        assert limiter.enqueue(str(USER_ID), f"other-{i}") == 0

    session = await service.begin(conversation.id, USER_ID)

    assert session.queued is True
    assert limiter.queue_position(str(USER_ID), str(conversation.id)) == 1
    assert len(runs.started) == 1
    assert str(conversation.id) in locks._locks


@pytest.mark.asyncio
async def test_begin_rejects_when_queue_is_full(env):
    _, conversation, locks, _, _, runs, service, _, _, _, limiter, _ = env
    for i in range(limiter.max_runs):
        limiter.enqueue(str(USER_ID), f"active-{i}")
    for i in range(limiter.max_queue):
        limiter.enqueue(str(USER_ID), f"waiting-{i}")

    with pytest.raises(ConcurrencyLimitExceeded) as exc_info:
        await service.begin(conversation.id, USER_ID)

    assert exc_info.value.status_code == 429
    assert "排队也满了" in exc_info.value.message
    assert runs.started == []
    assert str(conversation.id) not in locks._locks


@pytest.mark.asyncio
async def test_run_state_reports_active_run_and_progress(env):
    _, conversation, _, _, _, _, service, _, _, _, _, hub = env
    empty = await service.run_state(conversation.id, USER_ID)
    assert empty["active"] is False
    assert empty["status"] is None

    run = hub.create(
        run_id="r1", conversation_id=str(conversation.id), user_id=str(USER_ID)
    )
    hub.publish("r1", 'data: {"type":"text-delta","delta":"你好"}\n\n')
    state = await service.run_state(conversation.id, USER_ID)
    assert state["active"] is True
    assert state["run_id"] == "r1"
    assert state["status"] == "running"
    assert state["text_chars"] == 2

    hub.finish("r1", "succeeded")
    done = await service.run_state(conversation.id, USER_ID)
    assert done["active"] is False
    assert done["status"] == "succeeded"
    assert run.finished_at is not None


@pytest.mark.asyncio
async def test_cancel_active_sets_token_and_returns_flag(env):
    _, conversation, _, _, _, _, service, _, _, _, _, hub = env
    assert await service.cancel_active(conversation.id, USER_ID) is False

    run = hub.create(
        run_id="r1", conversation_id=str(conversation.id), user_id=str(USER_ID)
    )
    assert await service.cancel_active(conversation.id, USER_ID) is True
    assert run.token.cancelled
    assert run.cancel_event.is_set()


@pytest.mark.asyncio
async def test_subscribe_active_returns_none_without_run(env):
    _, conversation, _, _, _, _, service, _, _, _, _, hub = env
    assert await service.subscribe_active(conversation.id, USER_ID) is None

    hub.create(run_id="r1", conversation_id=str(conversation.id), user_id=str(USER_ID))
    hub.publish("r1", b"data: x\n\n")
    hub.finish("r1", "succeeded")
    assert await service.subscribe_active(conversation.id, USER_ID) is None


@pytest.mark.asyncio
async def test_cancel_while_queued_returns_from_wait_turn(env):
    limiter = UserRunLimiter(1)
    limiter.enqueue("u1", "other")
    assert limiter.enqueue("u1", "c1") == 1
    cancel_event = asyncio.Event()

    async def cancel_soon():
        await asyncio.sleep(0.01)
        cancel_event.set()

    task = asyncio.create_task(cancel_soon())
    got_turn = await limiter.wait_turn("u1", "c1", cancel_event)
    await task
    assert got_turn is False

    # 取消后释放队列位置；正在运行的 other 不受影响
    limiter.release("u1", "c1")
    assert limiter.queue_position("u1", "c1") is None
    assert limiter.active("u1") == 1


@pytest.mark.asyncio
async def test_wait_turn_gets_promoted_when_slot_frees(env):
    limiter = UserRunLimiter(1)
    limiter.enqueue("u1", "a")
    assert limiter.enqueue("u1", "b") == 1
    assert limiter.enqueue("u1", "c") == 2
    cancel_event = asyncio.Event()
    waiter = asyncio.create_task(limiter.wait_turn("u1", "b", cancel_event))
    await asyncio.sleep(0)
    assert not waiter.done()
    limiter.release("u1", "a")
    assert await waiter is True
    assert limiter.queue_position("u1", "b") == 0
    assert limiter.queue_position("u1", "c") == 1


def test_user_run_limiter_is_per_user_and_idempotent():
    limiter = UserRunLimiter(1)
    assert limiter.enqueue("u1", "a") == 0
    assert limiter.enqueue("u2", "b") == 0
    assert limiter.enqueue("u1", "c") == 1
    assert limiter.enqueue("u1", "a") == 0  # 同一 token 重复申请幂等
    limiter.release("u1", "a")
    # 释放 a 后 c 被提升为运行中
    assert limiter.queue_position("u1", "c") == 0
    assert limiter.active("u1") == 1
    assert limiter.active("u2") == 1
    limiter.release("u1", "c")
    limiter.release("u1", "c")  # 重复释放无害
    assert limiter.active("u1") == 0
