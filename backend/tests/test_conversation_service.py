import uuid

import pytest
from pydantic_ai.messages import WorkspaceRef

from app.core.config import settings
from app.core.exceptions import ConversationNotFound
from app.locks import ConversationLocks
from app.services.conversation_service import ConversationService
from app.storage.local import LocalStorage
from app.utils.title import DEFAULT_TITLE
from tests.fakes import (
    FakeAgents,
    FakeConversationRepo,
    FakeDb,
    FakeHistory,
    FakeRunRepo,
)

USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


class FakeSandbox:
    def __init__(self, fail=False):
        self.fail = fail
        self.destroyed = []

    async def destroy(self, ref):
        if self.fail:
            raise RuntimeError("docker down")
        self.destroyed.append(ref)


@pytest.fixture
def env(tmp_path):
    db = FakeDb()
    conversations = FakeConversationRepo()
    storage = LocalStorage(tmp_path)
    history = FakeHistory(messages=[{"id": "m1", "role": "user", "parts": []}])
    agents = FakeAgents()
    locks = ConversationLocks()
    sandbox = FakeSandbox()
    service = ConversationService(
        db,
        conversations=conversations,
        runs=FakeRunRepo(),
        storage=storage,
        history=history,
        agents=agents,
        locks=locks,
        sandbox=sandbox,
    )
    return db, conversations, storage, history, agents, locks, service, sandbox


@pytest.mark.asyncio
async def test_create_conversation_creates_workspace(env):
    db, _, storage, _, _, _, service, _ = env
    conversation = await service.create(USER_ID)
    assert conversation.title == DEFAULT_TITLE
    assert conversation.model == settings.default_model
    assert conversation.workspace_ref is None
    assert db.commits == 1
    workspace = storage.workspace_path(str(conversation.id))
    assert (workspace / "inputs").is_dir()
    assert (workspace / "outputs").is_dir()


@pytest.mark.asyncio
async def test_get_raises_when_missing_or_other_user(env):
    _, _, _, _, _, _, service, _ = env
    with pytest.raises(ConversationNotFound):
        await service.get(uuid.uuid4(), USER_ID)
    conversation = await service.create(USER_ID)
    with pytest.raises(ConversationNotFound):
        await service.get(conversation.id, uuid.uuid4())


@pytest.mark.asyncio
async def test_messages_uses_user_scope(env):
    _, _, _, history, _, _, service, _ = env
    conversation = await service.create(USER_ID)
    messages = await service.messages(conversation.id, USER_ID)
    assert messages == [{"id": "m1", "role": "user", "parts": []}]
    assert history.loaded == [(str(conversation.id), str(USER_ID))]


@pytest.mark.asyncio
async def test_delete_cleans_everything(env):
    _, conversations, storage, history, agents, locks, service, sandbox = env
    conversation = await service.create(USER_ID)
    cid = str(conversation.id)
    conversation.workspace_ref = "docker:pydantic-ai-abc123"
    await locks.acquire(cid)

    await service.delete(conversation.id, USER_ID)

    assert conversation.id not in conversations.items
    assert history.deleted == [(cid, str(USER_ID))]
    assert agents.dropped == [cid]
    assert cid not in locks._locks
    assert sandbox.destroyed == [
        WorkspaceRef(provider="docker", id="pydantic-ai-abc123")
    ]
    assert not storage.workspace_path(cid).exists()


@pytest.mark.asyncio
async def test_delete_tolerates_sandbox_destroy_failure(env):
    _, conversations, storage, _, _, _, service, sandbox = env
    sandbox.fail = True
    conversation = await service.create(USER_ID)
    conversation.workspace_ref = "docker:pydantic-ai-abc123"

    await service.delete(conversation.id, USER_ID)

    assert conversation.id not in conversations.items
    assert not storage.workspace_path(str(conversation.id)).exists()


@pytest.mark.asyncio
async def test_delete_tolerates_history_failure(env, tmp_path):
    db = FakeDb()
    conversations = FakeConversationRepo()
    storage = LocalStorage(tmp_path)
    history = FakeHistory(fail_delete=True)
    service = ConversationService(
        db,
        conversations=conversations,
        runs=FakeRunRepo(),
        storage=storage,
        history=history,
        agents=FakeAgents(),
        locks=ConversationLocks(),
        sandbox=FakeSandbox(),
    )
    conversation = await service.create(USER_ID)

    await service.delete(conversation.id, USER_ID)
    assert conversation.id not in conversations.items
