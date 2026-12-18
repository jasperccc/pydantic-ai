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

    async def start(self, conversation_id, user_id, model):
        run_id = uuid.uuid4()
        self.started.append((conversation_id, model))
        return run_id

    async def complete(self, run_id, conversation_id, result):
        self.completed.append(run_id)

    async def fail(self, run_id, error_code, error_message=None):
        self.failed.append((run_id, error_code))

    async def cancel(self, run_id):
        self.cancelled.append(run_id)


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
    )


@pytest.mark.asyncio
async def test_begin_locks_conversation_and_creates_run(env):
    _, conversation, locks, _, history, runs, service, _, sandbox, _, _ = env
    session = await service.begin(conversation.id, USER_ID)
    assert session.conversation_id == conversation.id
    assert session.agent is not None
    assert session.conversation_store is history.raw_store
    assert session.workspace == "new"
    assert sandbox.checked == []
    assert len(runs.started) == 1
    assert str(conversation.id) in locks._locks

    with pytest.raises(ConversationBusy):
        await service.begin(conversation.id, USER_ID)
    assert len(runs.started) == 1


@pytest.mark.asyncio
async def test_begin_passes_workspace_ref_when_container_available(env):
    _, conversation, _, _, _, _, service, _, sandbox, _, _ = env
    conversation.workspace_ref = "docker:pydantic-ai-abc123"

    session = await service.begin(conversation.id, USER_ID)

    assert sandbox.checked == ["pydantic-ai-abc123"]
    assert session.workspace == WorkspaceRef(provider="docker", id="pydantic-ai-abc123")


@pytest.mark.asyncio
async def test_begin_drops_workspace_ref_when_container_is_gone(env):
    _, conversation, _, _, _, _, service, _, sandbox, _, _ = env
    conversation.workspace_ref = "docker:pydantic-ai-abc123"
    sandbox.is_available = False

    session = await service.begin(conversation.id, USER_ID)

    assert sandbox.checked == ["pydantic-ai-abc123"]
    assert session.workspace == "new"


@pytest.mark.asyncio
async def test_begin_ignores_legacy_workspace_ref(env):
    _, conversation, _, _, _, _, service, _, sandbox, _, _ = env
    conversation.workspace_ref = str(conversation.id)

    session = await service.begin(conversation.id, USER_ID)

    assert sandbox.checked == []
    assert session.workspace == "new"


@pytest.mark.asyncio
async def test_begin_missing_conversation(env):
    _, _, _, _, _, _, service, _, _, _, _ = env
    with pytest.raises(ConversationNotFound):
        await service.begin(uuid.uuid4(), USER_ID)


@pytest.mark.asyncio
async def test_begin_rejects_when_budget_exhausted(env):
    _, conversation, locks, _, _, runs, service, budget, _, _, _ = env
    budget.remaining = Decimal("0.001")
    with pytest.raises(BudgetExhausted) as exc_info:
        await service.begin(conversation.id, USER_ID)
    assert exc_info.value.status_code == 429
    assert "今日预算不足" in exc_info.value.message
    assert runs.started == []
    assert str(conversation.id) not in locks._locks


@pytest.mark.asyncio
async def test_begin_releases_lock_and_fails_run_when_agent_fails(env):
    _, conversation, locks, agents, _, runs, service, _, _, _, _ = env
    agents.fail = True
    with pytest.raises(RunStartFailed):
        await service.begin(conversation.id, USER_ID)
    assert runs.failed and runs.failed[0][1] == "request_error"
    assert str(conversation.id) not in locks._locks


@pytest.mark.asyncio
async def test_abort_fails_run_and_releases_lock(env):
    _, conversation, locks, _, _, runs, service, _, _, _, _ = env
    session = await service.begin(conversation.id, USER_ID)
    await service.abort(session, "boom")
    assert runs.failed == [(session.run_id, "request_error")]
    assert str(conversation.id) not in locks._locks


@pytest.mark.asyncio
async def test_wrap_stream_releases_lock_after_normal_end(env):
    _, conversation, locks, _, _, runs, service, _, _, _, _ = env
    session = await service.begin(conversation.id, USER_ID)

    async def source():
        yield b"a"
        yield b"b"

    chunks = [chunk async for chunk in service.wrap_stream(session, source())]
    assert chunks == [b"a", b"b"]
    assert runs.failed == [(session.run_id, "stream_ended")]
    assert str(conversation.id) not in locks._locks


@pytest.mark.asyncio
async def test_wrap_stream_marks_failure_on_error(env):
    _, conversation, locks, _, _, runs, service, _, _, _, _ = env
    session = await service.begin(conversation.id, USER_ID)

    async def broken():
        yield b"a"
        raise RuntimeError("stream broken")

    with pytest.raises(RuntimeError):
        [chunk async for chunk in service.wrap_stream(session, broken())]
    assert runs.failed == [(session.run_id, "stream_error")]
    assert str(conversation.id) not in locks._locks


@pytest.mark.asyncio
async def test_begin_rejects_when_user_concurrency_limit_reached(env):
    _, conversation, locks, _, _, runs, service, _, _, _, limiter = env
    for i in range(limiter.max_runs):
        limiter.acquire(str(USER_ID), f"other-{i}")

    with pytest.raises(ConcurrencyLimitExceeded) as exc_info:
        await service.begin(conversation.id, USER_ID)

    assert exc_info.value.status_code == 429
    assert "上限" in exc_info.value.message
    assert runs.started == []
    assert str(conversation.id) not in locks._locks
    assert limiter.active(str(USER_ID)) == limiter.max_runs


@pytest.mark.asyncio
async def test_abort_releases_user_slot(env):
    _, conversation, _, _, _, _, service, _, _, _, limiter = env
    session = await service.begin(conversation.id, USER_ID)
    assert limiter.active(str(USER_ID)) == 1

    await service.abort(session, "boom")

    assert limiter.active(str(USER_ID)) == 0


@pytest.mark.asyncio
async def test_wrap_stream_releases_user_slot(env):
    _, conversation, _, _, _, _, service, _, _, _, limiter = env
    session = await service.begin(conversation.id, USER_ID)

    async def source():
        yield b"a"

    _ = [chunk async for chunk in service.wrap_stream(session, source())]

    assert limiter.active(str(USER_ID)) == 0


def test_user_run_limiter_is_per_user_and_idempotent():
    limiter = UserRunLimiter(1)
    limiter.acquire("u1", "a")
    limiter.acquire("u2", "b")
    with pytest.raises(ConcurrencyLimitExceeded):
        limiter.acquire("u1", "c")
    limiter.acquire("u1", "a")  # 同一 token 重复占用幂等
    limiter.release("u1", "a")
    limiter.release("u1", "a")  # 重复释放无害
    limiter.acquire("u1", "c")
    assert limiter.active("u1") == 1
    assert limiter.active("u2") == 1
