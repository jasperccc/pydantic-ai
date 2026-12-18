import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from pydantic_ai.messages import WorkspaceRef

from app.locks import ConversationLocks
from app.sandbox.docker import SandboxContainer
from app.services.sandbox_reaper import SandboxReaper

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=UTC)


class FakeResult:
    def __init__(self, rows):
        self._rows = rows

    def scalars(self):
        return self

    def all(self):
        return list(self._rows)


class FakeSession:
    def __init__(self, rows):
        self.rows = rows
        self.commits = 0

    async def execute(self, stmt):
        return FakeResult(self.rows)

    async def commit(self):
        self.commits += 1

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


class FakeSandbox:
    def __init__(self, containers=None, fail_destroy=False):
        self.containers = containers or []
        self.fail_destroy = fail_destroy
        self.destroyed = []

    async def destroy(self, ref):
        if self.fail_destroy:
            raise RuntimeError("docker down")
        self.destroyed.append(ref)

    async def list_containers(self):
        return list(self.containers)


def make_conversation(*, workspace_ref, last_run_at, created_at=None):
    return SimpleNamespace(
        id=uuid.uuid4(),
        workspace_ref=workspace_ref,
        last_run_at=last_run_at,
        created_at=created_at or last_run_at,
        status="active",
    )


def make_reaper(rows, sandbox, locks=None, idle_minutes=30):
    session = FakeSession(rows)
    reaper = SandboxReaper(
        session_factory=lambda: session,
        sandbox=sandbox,
        locks=locks or ConversationLocks(),
        idle_minutes=idle_minutes,
    )
    return reaper, session


@pytest.mark.asyncio
async def test_idle_conversation_container_is_destroyed_and_ref_cleared():
    old = NOW - timedelta(minutes=31)
    conversation = make_conversation(workspace_ref="docker:box-idle", last_run_at=old)
    sandbox = FakeSandbox(containers=[SandboxContainer("box-idle", old)])
    reaper, session = make_reaper([conversation], sandbox)

    report = await reaper.reap_once(NOW)

    assert report.idle_destroyed == ["box-idle"]
    assert conversation.workspace_ref is None
    assert sandbox.destroyed == [WorkspaceRef(provider="docker", id="box-idle")]
    # 已在闲置回收里销毁的容器不会再被当成孤儿重复处理
    assert report.orphans_destroyed == []
    assert session.commits == 1


@pytest.mark.asyncio
async def test_recently_active_conversation_keeps_container():
    recent = NOW - timedelta(minutes=5)
    conversation = make_conversation(
        workspace_ref="docker:box-active", last_run_at=recent
    )
    sandbox = FakeSandbox(containers=[SandboxContainer("box-active", recent)])
    reaper, _ = make_reaper([conversation], sandbox)

    report = await reaper.reap_once(NOW)

    assert report.idle_destroyed == []
    assert report.orphans_destroyed == []
    assert conversation.workspace_ref == "docker:box-active"
    assert sandbox.destroyed == []


@pytest.mark.asyncio
async def test_locked_conversation_is_not_reaped():
    old = NOW - timedelta(hours=2)
    conversation = make_conversation(workspace_ref="docker:box-busy", last_run_at=old)
    locks = ConversationLocks()
    await locks.acquire(str(conversation.id))
    sandbox = FakeSandbox(containers=[SandboxContainer("box-busy", old)])
    reaper, _ = make_reaper([conversation], sandbox, locks=locks)

    report = await reaper.reap_once(NOW)

    assert report.idle_destroyed == []
    assert report.orphans_destroyed == []
    assert conversation.workspace_ref == "docker:box-busy"
    assert sandbox.destroyed == []


@pytest.mark.asyncio
async def test_legacy_workspace_ref_is_ignored():
    old = NOW - timedelta(hours=2)
    conversation = make_conversation(
        workspace_ref=str(conversation_id := uuid.uuid4()), last_run_at=old
    )
    sandbox = FakeSandbox()
    reaper, _ = make_reaper([conversation], sandbox)

    report = await reaper.reap_once(NOW)

    assert report.idle_destroyed == []
    assert conversation.workspace_ref == str(conversation_id)
    assert sandbox.destroyed == []


@pytest.mark.asyncio
async def test_old_orphan_container_is_destroyed():
    old = NOW - timedelta(hours=2)
    sandbox = FakeSandbox(containers=[SandboxContainer("box-orphan", old)])
    reaper, _ = make_reaper([], sandbox)

    report = await reaper.reap_once(NOW)

    assert report.orphans_destroyed == ["box-orphan"]
    assert sandbox.destroyed == [WorkspaceRef(provider="docker", id="box-orphan")]


@pytest.mark.asyncio
async def test_recent_orphan_container_is_kept():
    recent = NOW - timedelta(minutes=1)
    sandbox = FakeSandbox(containers=[SandboxContainer("box-new", recent)])
    reaper, _ = make_reaper([], sandbox)

    report = await reaper.reap_once(NOW)

    assert report.orphans_destroyed == []
    assert sandbox.destroyed == []


@pytest.mark.asyncio
async def test_destroy_failure_keeps_ref_for_next_round():
    old = NOW - timedelta(hours=2)
    conversation = make_conversation(workspace_ref="docker:box-idle", last_run_at=old)
    sandbox = FakeSandbox(
        containers=[SandboxContainer("box-idle", old)], fail_destroy=True
    )
    reaper, _ = make_reaper([conversation], sandbox)

    report = await reaper.reap_once(NOW)

    assert report.idle_destroyed == []
    assert report.orphans_destroyed == []
    assert conversation.workspace_ref == "docker:box-idle"
