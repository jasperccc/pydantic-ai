import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest
from pydantic_ai import ToolDenied

from app.locks import ConversationLocks, UserRunLimiter
from app.models import Conversation, PendingApproval
from app.services.approval_reaper import ApprovalReaper

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=UTC)
USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


class FakeResult:
    def __init__(self, rows):
        self._rows = rows

    def scalars(self):
        return self

    def all(self):
        return list(self._rows)


class FakeSession:
    """同一份内存数据供多次 session 使用：get 取会话/审批行，execute 首次返回到期的行，之后返回全部 pending 行。"""

    def __init__(self, conversation, rows, due_rows=None):
        self.conversation = conversation
        self.rows = rows
        self.due_rows = rows if due_rows is None else due_rows
        self._executed = 0
        self.commits = 0
        self.added = []

    def add(self, instance):
        self.added.append(instance)

    async def get(self, model, id_):
        if model is Conversation:
            return self.conversation if self.conversation.id == id_ else None
        if model is PendingApproval:
            for row in self.rows:
                if row.id == id_:
                    return row
        return None

    async def execute(self, stmt):
        self._executed += 1
        if self._executed == 1:
            return FakeResult(self.due_rows)
        return FakeResult([r for r in self.rows if r.status == "pending"])

    async def commit(self):
        self.commits += 1

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


class FakeStore:
    def __init__(self):
        self.loaded = []
        self.saved = []

    async def load(self, conversation_id, scope=None):
        self.loaded.append((conversation_id, scope))
        return SimpleNamespace(deferred_tool_requests=object())

    async def save(self, result, scope=None):
        self.saved.append((result, scope))
        return []


class FakeHistory:
    def __init__(self):
        self.raw_store = FakeStore()


class FakeAgent:
    def __init__(self):
        self.runs = []

    async def run(self, **kwargs):
        self.runs.append(kwargs)
        return SimpleNamespace(output="好的，我换一个不需要审批的方案")


class FakeAgents:
    def __init__(self):
        self.agent = FakeAgent()

    async def get(self, conversation_id, model=None, **kwargs):
        return self.agent


class FakeRuns:
    def __init__(self):
        self.started = []
        self.completed = []
        self.failed = []

    async def start(self, conversation_id, user_id, model, prompt_version="v1"):
        run_id = uuid.uuid4()
        self.started.append((conversation_id, user_id, model))
        return run_id

    async def complete(self, run_id, conversation_id, result):
        self.completed.append(run_id)

    async def fail(self, run_id, error_code, error_message=None):
        self.failed.append((run_id, error_code))


class FakeSandbox:
    async def available(self, ref):
        return True


class FakeBudget:
    def __init__(self, remaining=Decimal("1.0")):
        self.remaining = remaining

    async def remaining_usd(self, user_id):
        return self.remaining


def make_row(conversation_id, *, due=True):
    return SimpleNamespace(
        id=uuid.uuid4(),
        conversation_id=conversation_id,
        user_id=USER_ID,
        tool_call_id="c1",
        tool_name="shell",
        subject="git push",
        reason="推送到远程仓库",
        status="pending",
        remember=False,
        expires_at=NOW - timedelta(minutes=1) if due else NOW + timedelta(minutes=5),
        decided_at=None,
        created_at=NOW - timedelta(minutes=11),
    )


def make_reaper(rows, *, locks=None, budget=None, due_rows=None, user_limiter=None):
    conversation = SimpleNamespace(
        id=rows[0].conversation_id,
        user_id=USER_ID,
        status="active",
        model="deepseek:deepseek-v4-pro",
        workspace_ref=None,
    )
    session = FakeSession(conversation, rows, due_rows=due_rows)
    agents = FakeAgents()
    runs = FakeRuns()
    history = FakeHistory()
    reaper = ApprovalReaper(
        session_factory=lambda: session,
        locks=locks or ConversationLocks(),
        user_limiter=user_limiter or UserRunLimiter(3),
        agents=agents,
        history=history,
        runs=runs,
        sandbox=FakeSandbox(),
        budget=budget or FakeBudget(),
        request_limit=200,
        min_run_budget_usd=0.01,
    )
    return reaper, session, agents, runs, history


@pytest.mark.asyncio
async def test_due_approval_is_denied_and_agent_continues():
    conversation_id = uuid.uuid4()
    row = make_row(conversation_id)
    reaper, session, agents, runs, history = make_reaper([row])

    report = await reaper.reap_once(NOW)

    assert report.expired_conversations == [str(conversation_id)]
    assert report.denied_calls == 1
    run_kwargs = agents.agent.runs[0]
    assert isinstance(run_kwargs["deferred_tool_results"].approvals["c1"], ToolDenied)
    assert "超时" in run_kwargs["deferred_tool_results"].approvals["c1"].message
    assert history.raw_store.saved
    assert len(runs.started) == 1
    assert len(runs.completed) == 1
    assert row.status == "expired"
    assert row.decided_at == NOW
    assert session.commits >= 1
    assert any(
        getattr(log, "action", None) == "approval.expired" for log in session.added
    )


@pytest.mark.asyncio
async def test_expired_audit_written_before_complete_supersedes():
    conversation_id = uuid.uuid4()
    row = make_row(conversation_id)
    reaper, session, _, runs, _ = make_reaper([row])

    async def complete(run_id, conversation_id, result):
        # 模拟 RunService.complete：正常结束会把仍为 pending 的旧审批标成 superseded
        if row.status == "pending":
            row.status = "superseded"

    runs.complete = complete

    await reaper.reap_once(NOW)

    assert row.status == "expired"
    assert any(
        getattr(log, "action", None) == "approval.expired" for log in session.added
    )


@pytest.mark.asyncio
async def test_locked_conversation_is_skipped():
    conversation_id = uuid.uuid4()
    row = make_row(conversation_id)
    locks = ConversationLocks()
    await locks.acquire(str(conversation_id))
    reaper, _, agents, runs, _ = make_reaper([row], locks=locks)

    report = await reaper.reap_once(NOW)

    assert report.expired_conversations == []
    assert agents.agent.runs == []
    assert runs.started == []
    assert row.status == "pending"


@pytest.mark.asyncio
async def test_no_due_rows_does_nothing():
    conversation_id = uuid.uuid4()
    row = make_row(conversation_id, due=False)
    reaper, _, agents, runs, _ = make_reaper([row], due_rows=[])

    report = await reaper.reap_once(NOW)

    assert report.expired_conversations == []
    assert agents.agent.runs == []
    assert runs.started == []
    assert row.status == "pending"


@pytest.mark.asyncio
async def test_budget_exhausted_expires_without_running_agent():
    conversation_id = uuid.uuid4()
    row = make_row(conversation_id)
    reaper, _, agents, runs, _ = make_reaper(
        [row], budget=FakeBudget(remaining=Decimal(0))
    )

    report = await reaper.reap_once(NOW)

    assert report.denied_calls == 1
    assert agents.agent.runs == []
    assert runs.started == []
    assert row.status == "expired"


@pytest.mark.asyncio
async def test_user_concurrency_limit_skips_and_keeps_pending():
    conversation_id = uuid.uuid4()
    row = make_row(conversation_id)
    limiter = UserRunLimiter(1)
    limiter.enqueue(str(USER_ID), "other-conversation")
    reaper, _, agents, runs, _ = make_reaper([row], user_limiter=limiter)

    report = await reaper.reap_once(NOW)

    assert report.expired_conversations == []
    assert agents.agent.runs == []
    assert runs.started == []
    assert row.status == "pending"
    assert limiter.active(str(USER_ID)) == 1
