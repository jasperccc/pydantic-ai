import uuid
from types import SimpleNamespace

import pytest
from pydantic_ai import Agent
from pydantic_ai.messages import WorkspaceRef
from pydantic_ai.models.test import TestModel
from pydantic_ai.workspaces import WorkspaceUnavailableError
from pydantic_ai_harness.step_persistence import InMemoryStepStore, StepPersistence

from app.core.exceptions import CheckpointNotFound
from app.locks import ConversationLocks, UserRunLimiter
from app.services.chat_service import ChatService, is_sandbox_error
from app.services.checkpoints import load_checkpoint
from app.services.run_hub import RunHub
from tests.fakes import FakeAgents, FakeApprovals, FakeConversationRepo, FakeHistory

USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


@pytest.mark.asyncio
async def test_step_persistence_records_checkpoint_and_loads_history():
    store = InMemoryStepStore()
    agent = Agent(
        TestModel(),
        capabilities=[StepPersistence(store=store, capture_frontier=True)],
    )
    await agent.run("帮我统计一下数据", conversation_id="conv-1", run_id="run-1")

    runs = await store.list_runs(conversation_id="conv-1")
    assert [r.run_id for r in runs] == ["run-1"]
    snapshots = await store.list_snapshots(run_id="run-1", include_interrupted=True)
    assert snapshots

    history = await load_checkpoint(store, "run-1")
    assert history
    assert any("统计" in str(m) for m in history)


@pytest.mark.asyncio
async def test_load_checkpoint_missing_raises():
    store = InMemoryStepStore()
    with pytest.raises(CheckpointNotFound):
        await load_checkpoint(store, "does-not-exist")
    with pytest.raises(CheckpointNotFound):
        await load_checkpoint(None, "run-1")


def test_is_sandbox_error_detects_direct_and_grouped_errors():
    direct = WorkspaceUnavailableError("container gone")
    assert is_sandbox_error(direct)
    grouped = ExceptionGroup("boom", [RuntimeError("x"), direct])
    assert is_sandbox_error(grouped)
    wrapped = RuntimeError("run failed")
    wrapped.__cause__ = WorkspaceUnavailableError("gone")
    assert is_sandbox_error(wrapped)
    assert not is_sandbox_error(RuntimeError("just a bug"))


class FakeBudget:
    budget_usd = 2.0

    async def remaining_usd(self, user_id):
        from decimal import Decimal

        return Decimal("1.0")


class FakeRuns:
    def __init__(self):
        self.started = []
        self.failed = []
        self.items = {}

    async def start(self, conversation_id, user_id, model, prompt_version="v1"):
        run_id = uuid.uuid4()
        self.started.append((run_id, conversation_id))
        return run_id

    async def get(self, run_id):
        return self.items.get(run_id)

    async def latest(self, conversation_id):
        rows = [r for r in self.items.values() if r.conversation_id == conversation_id]
        return rows[-1] if rows else None

    async def fail(self, run_id, error_code, error_message=None):
        self.failed.append((run_id, error_code))


class FakeSandbox:
    async def available(self, ref):
        return True


@pytest.mark.asyncio
async def test_resume_builds_session_from_checkpoint(monkeypatch):
    conversations = FakeConversationRepo()
    conversation = conversations.create(
        id=uuid.uuid4(),
        user_id=USER_ID,
        title="新会话",
        model="deepseek:deepseek-v4-pro",
        workspace_ref="docker:pydantic-ai-abc123",
    )
    runs = FakeRuns()
    source_run_id = uuid.uuid4()
    runs.items[source_run_id] = SimpleNamespace(
        id=source_run_id, conversation_id=conversation.id, project_id=None
    )
    service = ChatService(
        conversations=conversations,
        locks=ConversationLocks(),
        user_limiter=UserRunLimiter(3),
        agents=FakeAgents(),
        history=FakeHistory(),
        runs=runs,
        budget=FakeBudget(),
        sandbox=FakeSandbox(),
        approvals=FakeApprovals(),
        hub=RunHub(),
        request_limit=200,
        step_store=object(),
    )

    async def fake_load(store, run_id):
        assert run_id == str(source_run_id)
        return ["checkpoint-history"]

    captured = {}

    async def fake_launch(session, raw_body, answers):
        captured["session"] = session
        captured["body"] = raw_body
        captured["answers"] = answers
        return "new-run-id"

    monkeypatch.setattr("app.services.chat_service.load_checkpoint", fake_load)
    monkeypatch.setattr(service, "launch", fake_launch)

    new_run_id = await service.resume(conversation.id, USER_ID, run_id=source_run_id)

    assert new_run_id == "new-run-id"
    session = captured["session"]
    assert session.message_history == ["checkpoint-history"]
    assert session.workspace == WorkspaceRef(provider="docker", id="pydantic-ai-abc123")
    assert b"submit-message" in captured["body"]
    assert captured["answers"] == []
    assert len(runs.started) == 1


@pytest.mark.asyncio
async def test_resume_unknown_run_raises_checkpoint_not_found():
    conversations = FakeConversationRepo()
    conversation = conversations.create(
        id=uuid.uuid4(),
        user_id=USER_ID,
        title="新会话",
        model="deepseek:deepseek-v4-pro",
        workspace_ref=None,
    )
    service = ChatService(
        conversations=conversations,
        locks=ConversationLocks(),
        user_limiter=UserRunLimiter(3),
        agents=FakeAgents(),
        history=FakeHistory(),
        runs=FakeRuns(),
        budget=FakeBudget(),
        sandbox=FakeSandbox(),
        approvals=FakeApprovals(),
        hub=RunHub(),
        request_limit=200,
        step_store=object(),
    )
    with pytest.raises(CheckpointNotFound):
        await service.resume(conversation.id, USER_ID, run_id=uuid.uuid4())
