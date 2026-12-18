import uuid

import pytest

from app.application.conversation_service import ConversationService
from app.core.config import settings
from app.domain.errors import ConversationNotFound
from app.domain.title import DEFAULT_TITLE
from app.infra.locks import ConversationLocks
from app.infra.storage.local import LocalStorage
from tests.fakes import FakeAgents, FakeHistory, FakeUoW

USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


@pytest.fixture
def env(tmp_path):
    uow = FakeUoW()
    storage = LocalStorage(tmp_path)
    history = FakeHistory(messages=[{"id": "m1", "role": "user", "parts": []}])
    agents = FakeAgents()
    locks = ConversationLocks()
    service = ConversationService(
        uow, storage=storage, history=history, agents=agents, locks=locks
    )
    return uow, storage, history, agents, locks, service


@pytest.mark.asyncio
async def test_create_conversation_creates_workspace(env):
    uow, storage, _, _, _, service = env
    conversation = await service.create(USER_ID)
    assert conversation.title == DEFAULT_TITLE
    assert conversation.model == settings.default_model
    assert uow.commits == 1
    workspace = storage.workspace_path(str(conversation.id))
    assert (workspace / "inputs").is_dir()
    assert (workspace / "outputs").is_dir()


@pytest.mark.asyncio
async def test_get_raises_when_missing_or_other_user(env):
    _, _, _, _, _, service = env
    with pytest.raises(ConversationNotFound):
        await service.get(uuid.uuid4(), USER_ID)
    conversation = await service.create(USER_ID)
    with pytest.raises(ConversationNotFound):
        await service.get(conversation.id, uuid.uuid4())


@pytest.mark.asyncio
async def test_messages_uses_user_scope(env):
    _, _, history, _, _, service = env
    conversation = await service.create(USER_ID)
    messages = await service.messages(conversation.id, USER_ID)
    assert messages == [{"id": "m1", "role": "user", "parts": []}]
    assert history.loaded == [(str(conversation.id), str(USER_ID))]


@pytest.mark.asyncio
async def test_delete_cleans_everything(env):
    uow, storage, history, agents, locks, service = env
    conversation = await service.create(USER_ID)
    cid = str(conversation.id)
    await locks.acquire(cid)

    await service.delete(conversation.id, USER_ID)

    assert conversation.id not in uow.conversations.items
    assert history.deleted == [(cid, str(USER_ID))]
    assert agents.dropped == [cid]
    assert cid not in locks._locks
    assert not storage.workspace_path(cid).exists()


@pytest.mark.asyncio
async def test_delete_tolerates_history_failure(env, tmp_path):
    uow = FakeUoW()
    storage = LocalStorage(tmp_path)
    history = FakeHistory(fail_delete=True)
    service = ConversationService(
        uow,
        storage=storage,
        history=history,
        agents=FakeAgents(),
        locks=ConversationLocks(),
    )
    conversation = await service.create(USER_ID)

    await service.delete(conversation.id, USER_ID)
    assert conversation.id not in uow.conversations.items
