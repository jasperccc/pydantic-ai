import asyncio

from app.core.exceptions import ConcurrencyLimitExceeded, ConversationBusy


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


class UserRunLimiter:
    """进程内每用户并发运行上限：同一用户同时最多 max_runs 个 run。阶段 3 多实例时换 Redis/DB 计数。"""

    def __init__(self, max_runs: int = 3) -> None:
        self._max_runs = max_runs
        self._active: dict[str, set[str]] = {}

    @property
    def max_runs(self) -> int:
        return self._max_runs

    def acquire(self, user_id: str, token: str) -> None:
        """占用一个运行名额；token 用会话 ID，重复占用同一 token 是幂等的。"""
        tokens = self._active.setdefault(user_id, set())
        if token in tokens:
            return
        if len(tokens) >= self._max_runs:
            raise ConcurrencyLimitExceeded(self._max_runs)
        tokens.add(token)

    def release(self, user_id: str, token: str) -> None:
        tokens = self._active.get(user_id)
        if not tokens:
            return
        tokens.discard(token)
        if not tokens:
            self._active.pop(user_id, None)

    def active(self, user_id: str) -> int:
        return len(self._active.get(user_id, ()))
