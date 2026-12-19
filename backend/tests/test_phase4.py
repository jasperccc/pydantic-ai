"""阶段 4 服务层测试：项目、模板、提示词灰度、记忆、反馈、评测、用量。"""

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select
from sqlalchemy.dialects import postgresql

from app.agents.prompts import PROMPT_VERSIONS, resolve_prompt
from app.core.config import settings
from app.core.exceptions import AppError, ConversationNotFound, ProjectNotFound
from app.locks import ConversationLocks
from app.repositories.run_repository import UsageRepository
from app.services.conversation_service import ConversationService
from app.services.eval_service import EvalService
from app.services.feedback_service import FeedbackService
from app.services.memory_service import MemoryService
from app.services.project_service import ProjectService
from app.services.templates import list_templates
from app.services.usage_service import UsageService
from app.storage.local import LocalStorage
from tests.fakes import (
    FakeConversationRepo,
    FakeDb,
    FakeFileRepo,
    FakeHistory,
    FakeRunRepo,
)

USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


class FakeProjectRepo:
    def __init__(self):
        self.items = {}
        self.pending = set()

    def create(self, *, id, user_id, name, description=None):
        now = datetime.now(UTC)
        project = SimpleNamespace(
            id=id,
            user_id=user_id,
            name=name,
            description=description,
            archived=False,
            created_at=now,
            updated_at=now,
        )
        self.items[id] = project
        return project

    async def get_for_user(self, project_id, user_id, *, for_update=False):
        project = self.items.get(project_id)
        if project is None or project.user_id != user_id:
            return None
        return project

    async def list_for_user(self, user_id, limit=100, *, archived=False):
        return [
            p
            for p in self.items.values()
            if p.user_id == user_id and p.archived == archived
        ][:limit]

    async def has_pending_work(self, conversation_ids):
        return bool(self.pending.intersection(conversation_ids))

    async def delete(self, project):
        self.items.pop(project.id, None)


class FakeAgentsDrop:
    def __init__(self):
        self.dropped = []

    def drop(self, cid):
        self.dropped.append(cid)


@pytest.fixture
def project_env(tmp_path):
    db = FakeDb()
    projects = FakeProjectRepo()
    conversations = FakeConversationRepo()
    storage = LocalStorage(tmp_path)
    agents = FakeAgentsDrop()
    files = FakeFileRepo()
    service = ProjectService(
        db,
        projects=projects,
        conversations=conversations,
        storage=storage,
        agents=agents,
        files=files,
        locks=ConversationLocks(),
        sandbox=AsyncMock(),
    )
    return db, projects, conversations, storage, agents, files, service


@pytest.mark.asyncio
async def test_project_crud_and_shared_workspace(project_env):
    db, _, conversations, storage, agents, _, service = project_env
    with pytest.raises(AppError):
        await service.create(USER_ID, "   ")

    project = await service.create(USER_ID, " 销售分析 ", "  ")
    assert project.name == "销售分析"
    assert project.description is None
    assert (storage.workspace_path(str(project.id)) / "inputs").is_dir()
    assert db.commits == 1

    listed = await service.list(USER_ID)
    assert listed[0]["conversation_count"] == 0
    assert listed[0]["name"] == "销售分析"

    # 会话加入项目：不单独建目录，记录 project_id
    conversation = conversations.create(
        id=uuid.uuid4(),
        user_id=USER_ID,
        title="新会话",
        model=settings.default_model,
        workspace_ref=None,
        project_id=project.id,
    )
    assert (await service.list(USER_ID))[0]["conversation_count"] == 1
    assert [c.id for c in await service.conversations(project.id, USER_ID)] == [
        conversation.id
    ]
    assert await service.files(project.id, USER_ID) == []
    with pytest.raises(ProjectNotFound):
        await service.conversations(project.id, uuid.uuid4())

    updated = await service.update(
        project.id, USER_ID, name="Q4 销售", description="年度"
    )
    assert updated.name == "Q4 销售"
    assert updated.description == "年度"

    storage.save_input(str(project.id), "data.csv", b"sample")
    await service.update(project.id, USER_ID, archived=True)
    assert await service.list(USER_ID) == []
    archived = await service.list(USER_ID, archived=True)
    assert archived[0]["archived"] and archived[0]["conversation_count"] == 1
    assert conversation.project_id == project.id
    assert storage.read(str(project.id), "inputs/data.csv") == b"sample"
    assert not agents.dropped
    await service.update(project.id, USER_ID, archived=False)
    assert await service.list(USER_ID, archived=True) == []
    assert (await service.list(USER_ID))[0]["id"] == project.id
    assert storage.read(str(project.id), "inputs/data.csv") == b"sample"


@pytest.mark.asyncio
async def test_archived_project_blocks_new_conversations_until_restored(project_env):
    db, projects, conversations, storage, agents, _, service = project_env
    project = await service.create(USER_ID, "销售")
    chats = ConversationService(
        db,
        projects=projects,
        conversations=conversations,
        runs=FakeRunRepo(),
        storage=storage,
        history=FakeHistory(),
        agents=agents,
        locks=ConversationLocks(),
        sandbox=AsyncMock(),
    )
    await service.update(project.id, USER_ID, archived=True)
    with pytest.raises(AppError) as error:
        await chats.create(USER_ID, project.id)
    assert error.value.status_code == 409
    assert not conversations.items
    await service.update(project.id, USER_ID, archived=False)
    assert (await chats.create(USER_ID, project.id)).project_id == project.id


@pytest.mark.asyncio
async def test_project_delete_requires_owner_archive_and_confirmation(project_env):
    _, _, _, storage, _, _, service = project_env
    project = await service.create(USER_ID, "销售")
    storage.save_input(str(project.id), "keep.txt", b"keep")
    with pytest.raises(AppError) as error:
        await service.delete(project.id, USER_ID, confirm=True)
    assert error.value.status_code == 409
    await service.update(project.id, USER_ID, archived=True)
    with pytest.raises(ProjectNotFound):
        await service.delete(project.id, uuid.uuid4(), confirm=True)
    with pytest.raises(AppError) as error:
        await service.delete(project.id, USER_ID)
    assert error.value.status_code == 409
    assert storage.read(str(project.id), "inputs/keep.txt") == b"keep"
    assert len(await service.list(USER_ID, archived=True)) == 1


@pytest.mark.asyncio
async def test_project_delete_blocks_busy_then_cleans_only_shared_files(project_env):
    _, projects, conversations, storage, agents, files, service = project_env
    project = await service.create(USER_ID, "共享")
    shared = [
        conversations.create(
            id=uuid.uuid4(),
            user_id=USER_ID,
            title="会话",
            model=settings.default_model,
            workspace_ref="docker:shared",
            project_id=project.id,
        )
        for _ in range(2)
    ]
    storage.save_input(str(project.id), "input.csv", b"a")
    other = uuid.uuid4()
    for cid in [shared[0].id, shared[1].id, other]:
        files.create(
            id=uuid.uuid4(),
            conversation_id=cid,
            run_id=None,
            kind="input",
            path="inputs/input.csv",
            filename="input.csv",
            mime="text/csv",
            size_bytes=1,
            sha256=None,
        )
    await service.update(project.id, USER_ID, archived=True)
    await service._locks.acquire(str(shared[1].id))
    with pytest.raises(AppError) as error:
        await service.delete(project.id, USER_ID, confirm=True)
    assert error.value.status_code == 409
    assert not service._locks.is_locked(str(shared[0].id))
    assert service._locks.is_locked(str(shared[1].id))
    service._locks.release(str(shared[1].id))

    projects.pending.add(shared[0].id)
    with pytest.raises(AppError) as error:
        await service.delete(project.id, USER_ID, confirm=True)
    assert error.value.status_code == 409
    assert all(c.project_id == project.id for c in shared)
    assert storage.read(str(project.id), "inputs/input.csv") == b"a"
    assert len(files.items) == 3
    service._sandbox.destroy.assert_not_awaited()

    projects.pending.clear()
    await service.delete(project.id, USER_ID, confirm=True)
    assert all(c.project_id is None and c.workspace_ref is None for c in shared)
    assert all(c.id in conversations.items for c in shared)
    assert [row.conversation_id for row in files.items.values()] == [other]
    assert set(agents.dropped) == {str(c.id) for c in shared}
    assert not storage.workspace_path(str(project.id)).exists()
    service._sandbox.destroy.assert_awaited_once()
    with pytest.raises(ProjectNotFound):
        await service.update(project.id, USER_ID, name="x")


def test_templates_are_well_formed():
    templates = list_templates()
    ids = [t["id"] for t in templates]
    assert len(ids) == len(set(ids)) >= 5
    for template in templates:
        assert template["title"] and template["description"] and template["prompt"]
        if template["needs_upload"]:
            assert template["sample_file"] or template["id"] == "file-organize"


def test_resolve_prompt_canary(monkeypatch):
    version, instructions = resolve_prompt(str(USER_ID))
    assert version == "v1"
    assert instructions == PROMPT_VERSIONS["v1"]

    monkeypatch.setattr(settings, "prompt_canary_version", "v2")
    monkeypatch.setattr(settings, "prompt_canary_percent", 100)
    monkeypatch.setitem(PROMPT_VERSIONS, "v2", "新提示词")
    assert resolve_prompt(str(USER_ID)) == ("v2", "新提示词")
    monkeypatch.setattr(settings, "prompt_canary_percent", 0)
    assert resolve_prompt(str(USER_ID))[0] == "v1"
    monkeypatch.delitem(PROMPT_VERSIONS, "v2")


class FakeMemoryStore:
    def __init__(self):
        self.files = {}

    async def list_paths(self, prefix, limit=100):
        return [p for p in self.files if p.startswith(prefix)][:limit]

    async def read(self, path, max_chars=2000):
        if path not in self.files:
            return None
        return SimpleNamespace(content=self.files[path], version=3, truncated=False)

    async def delete(self, path, expected_version=None):
        self.files.pop(path, None)


@pytest.mark.asyncio
async def test_memory_list_and_delete_scoped_to_user():
    store = FakeMemoryStore()
    store.files[f"{USER_ID}/main/MEMORY.md"] = "喜欢简洁回答"
    store.files["other/main/MEMORY.md"] = "别人的"
    service = MemoryService(store)

    items = await service.list(str(USER_ID))
    assert len(items) == 1
    assert items[0]["name"] == "MEMORY.md"
    assert items[0]["content"] == "喜欢简洁回答"

    with pytest.raises(AppError):
        await service.delete(str(USER_ID), "other/main/MEMORY.md")
    with pytest.raises(AppError):
        await service.delete(str(USER_ID), f"{USER_ID}/../x")
    with pytest.raises(AppError):
        await service.delete(str(USER_ID), f"{USER_ID}/missing.md")

    await service.delete(str(USER_ID), f"{USER_ID}/main/MEMORY.md")
    assert await service.list(str(USER_ID)) == []
    assert "other/main/MEMORY.md" in store.files
    # 存储不可用时返回空列表
    assert await MemoryService(None).list(str(USER_ID)) == []


class FakeFeedbackRepo:
    def __init__(self):
        self.rows = []

    def create(self, **kwargs):
        row = SimpleNamespace(**kwargs, created_at=datetime.now(UTC))
        self.rows.append(row)
        return row

    async def get_for_message(self, conversation_id, message_id, user_id):
        for row in self.rows:
            if (
                row.conversation_id == conversation_id
                and row.message_id == message_id
                and row.user_id == user_id
            ):
                return row
        return None

    async def list_recent(self, rating=None, limit=100):
        rows = [r for r in self.rows if rating is None or r.rating == rating]
        return rows[:limit]


@pytest.mark.asyncio
async def test_feedback_upsert_and_validation():
    db = FakeDb()
    conversations = FakeConversationRepo()
    conversation = conversations.create(
        id=uuid.uuid4(),
        user_id=USER_ID,
        title="t",
        model="m",
        workspace_ref=None,
    )
    repo = FakeFeedbackRepo()
    service = FeedbackService(db, feedback=repo, conversations=conversations)

    first = await service.submit(conversation.id, USER_ID, message_id="msg-1", rating=1)
    assert first["rating"] == 1
    second = await service.submit(
        conversation.id, USER_ID, message_id="msg-1", rating=-1, comment=" 不对 "
    )
    assert second["id"] == first["id"]
    assert second["rating"] == -1
    assert second["comment"] == "不对"
    assert len(repo.rows) == 1
    assert len(await service.list_recent(rating=-1)) == 1
    assert len(await service.list_recent(rating=1)) == 0

    with pytest.raises(AppError):
        await service.submit(conversation.id, USER_ID, message_id="m", rating=0)
    with pytest.raises(ConversationNotFound):
        await service.submit(conversation.id, uuid.uuid4(), message_id="m", rating=1)


class FakeEvalRepo:
    def __init__(self):
        self.rows = []

    def create(self, **kwargs):
        row = SimpleNamespace(**kwargs, created_at=datetime.now(UTC))
        self.rows.append(row)
        return row

    async def list_recent(self, limit=50):
        return self.rows[:limit]


@pytest.mark.asyncio
async def test_eval_record_and_list():
    repo = FakeEvalRepo()
    service = EvalService(FakeDb(), evals=repo)
    recorded = await service.record(
        {
            "label": "baseline-v1",
            "model": "deepseek:deepseek-v4-pro",
            "prompt_version": "v1",
            "cases": 5,
            "passed": 4,
            "score": 0.8,
            "avg_cost_usd": 0.02,
            "avg_duration_ms": 12000,
            "details": {"cases": [{"id": "T1", "passed": True}]},
        }
    )
    assert recorded["score"] == 0.8
    assert recorded["passed"] == 4
    rows = await service.list_recent()
    assert rows[0]["label"] == "baseline-v1"
    assert rows[0]["details"]["cases"][0]["id"] == "T1"


class FakeUsageRepo:
    def __init__(self):
        self.today_cost = 0.0
        self.platform_calls = 0

    async def user_totals(self, user_id, since):
        return {
            "runs": 2,
            "succeeded": 2,
            "input_tokens": 100,
            "output_tokens": 50,
            "cost_usd": 0.01,
            "avg_duration_ms": 1000.0,
        }

    async def user_breakdown(self, user_id, since):
        return [{"model": "m", "prompt_version": "v1", "runs": 2}]

    async def user_daily(self, user_id, since):
        return [{"day": "2026-01-01", "runs": 2, "cost_usd": 0.01, "tokens": 150}]

    async def platform_totals(self, since):
        self.platform_calls += 1
        if self.platform_calls % 2 == 0:
            return {
                "runs": 1,
                "succeeded": 1,
                "input_tokens": 1,
                "output_tokens": 1,
                "cost_usd": self.today_cost,
                "avg_duration_ms": 1.0,
                "active_users": 1,
            }
        return {
            "runs": 4,
            "succeeded": 1,
            "input_tokens": 10,
            "output_tokens": 10,
            "cost_usd": 0.2,
            "avg_duration_ms": 10.0,
            "active_users": 2,
        }

    async def platform_breakdown(self, since):
        return []

    async def top_users(self, since, limit=10):
        return []


class FakeCountDb:
    async def execute(self, stmt):
        return SimpleNamespace(scalar_one=lambda: 3)


@pytest.mark.asyncio
async def test_usage_service_me_and_overview_alerts(monkeypatch):
    repo = FakeUsageRepo()
    service = UsageService(FakeDb(), usage=repo)
    me = await service.me(USER_ID, days=7)
    assert me["days"] == 7
    assert me["totals"]["runs"] == 2
    assert me["daily"][0]["tokens"] == 150
    assert me["daily_budget_usd"] == settings.daily_budget_usd

    overview = await UsageService(FakeCountDb(), usage=repo).overview(days=30)
    assert overview["totals"]["users"] == 3
    assert overview["totals"]["active_users"] == 2
    # 成功率 1/4 < 70% 应触发告警
    assert any("成功率" in alert for alert in overview["alerts"])

    repo.today_cost = settings.daily_budget_usd + 1
    for threshold, expected in [
        (0, False),
        (repo.today_cost + 1, False),
        (repo.today_cost, True),
    ]:
        monkeypatch.setattr(settings, "platform_daily_alert_usd", threshold)
        overview = await UsageService(FakeCountDb(), usage=repo).overview(days=30)
        assert any("今日平台费用" in alert for alert in overview["alerts"]) is expected


def test_usage_repository_sql_compiles():
    dialect = postgresql.dialect()
    stmt = select(*UsageRepository._breakdown_columns()).group_by(
        UsageRepository._breakdown_columns()[0],
        UsageRepository._breakdown_columns()[1],
    )
    sql = str(stmt.compile(dialect=dialect))
    assert "CASE WHEN" in sql.upper()
    assert "FILTER (WHERE" in sql.upper()
