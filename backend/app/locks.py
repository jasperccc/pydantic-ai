import asyncio

from app.core.exceptions import ConversationBusy


class ConversationLocks:
    """进程内会话锁：同一会话同一时刻只允许一个 run。阶段 3 多实例时换成 PG advisory lock。"""

    def __init__(self) -> None:
        self._locks: dict[str, asyncio.Lock] = {}
        self._guard = asyncio.Lock()

    async def acquire(self, conversation_id: str) -> None:
        async with self._guard:
            lock = self._locks.get(conversation_id)
            if lock is None:
                lock = asyncio.Lock()
                self._locks[conversation_id] = lock
            if lock.locked():
                raise ConversationBusy()
            # 无竞争时 asyncio.Lock.acquire() 不会挂起，检查与占用在同一事件循环 tick 内完成
            await lock.acquire()

    def release(self, conversation_id: str) -> None:
        lock = self._locks.get(conversation_id)
        if lock is None:
            return
        if lock.locked():
            lock.release()
        if not lock.locked():
            self._locks.pop(conversation_id, None)

    def drop(self, conversation_id: str) -> None:
        self._locks.pop(conversation_id, None)

    def is_locked(self, conversation_id: str) -> bool:
        lock = self._locks.get(conversation_id)
        return lock is not None and lock.locked()
