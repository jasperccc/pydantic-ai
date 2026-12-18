import pytest

from app.domain.errors import ConversationBusy
from app.infra.locks import ConversationLocks


@pytest.mark.asyncio
async def test_acquire_and_release():
    locks = ConversationLocks()
    await locks.acquire("c1")
    with pytest.raises(ConversationBusy):
        await locks.acquire("c1")
    locks.release("c1")
    await locks.acquire("c1")
    locks.release("c1")
    assert locks._locks == {}


@pytest.mark.asyncio
async def test_different_conversations_do_not_block():
    locks = ConversationLocks()
    await locks.acquire("c1")
    await locks.acquire("c2")
    locks.release("c1")
    locks.release("c2")


def test_release_unknown_or_drop():
    locks = ConversationLocks()
    locks.release("missing")
    locks.drop("missing")
