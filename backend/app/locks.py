import asyncio
from collections import deque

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
    """进程内每用户并发运行名额 + FIFO 排队。

    名额已满时不再直接拒绝，而是进入队列等待（`enqueue` → 后台任务 `wait_turn`），
    队列也满时才抛 429。`try_acquire` 给审批超时回收这种“没空位就下轮再来”的场景用。
    """

    def __init__(self, max_runs: int = 3, max_queue: int = 5) -> None:
        self._max_runs = max_runs
        self._max_queue = max_queue
        self._active: dict[str, set[str]] = {}
        self._waiting: dict[str, deque[str]] = {}
        self._events: dict[tuple[str, str], asyncio.Event] = {}

    @property
    def max_runs(self) -> int:
        return self._max_runs

    @property
    def max_queue(self) -> int:
        return self._max_queue

    def active(self, user_id: str) -> int:
        return len(self._active.get(user_id, ()))

    def queue_position(self, user_id: str, token: str) -> int | None:
        """None 未占用/未排队；0 正在运行；>=1 排队位次。"""
        if token in self._active.get(user_id, ()):
            return 0
        queue = self._waiting.get(user_id)
        if queue and token in queue:
            return queue.index(token) + 1
        return None

    def try_acquire(self, user_id: str, token: str) -> bool:
        """有空位就立即占用并返回 True，否则返回 False（不排队）。"""
        tokens = self._active.setdefault(user_id, set())
        if token in tokens:
            return True
        if len(tokens) >= self._max_runs:
            return False
        tokens.add(token)
        return True

    def enqueue(self, user_id: str, token: str) -> int:
        """申请名额：有空位返回 0，否则排队返回位次（1 起）；队列满抛 429。"""
        current = self.queue_position(user_id, token)
        if current is not None:
            return current
        if self.try_acquire(user_id, token):
            return 0
        queue = self._waiting.setdefault(user_id, deque())
        if len(queue) >= self._max_queue:
            raise ConcurrencyLimitExceeded(self._max_runs, self._max_queue)
        queue.append(token)
        self._events[(user_id, token)] = asyncio.Event()
        return len(queue)

    async def wait_turn(
        self, user_id: str, token: str, cancel_event: asyncio.Event
    ) -> bool:
        """等到轮到自己（返回 True）或在排队期间被取消（返回 False）。"""
        if self.queue_position(user_id, token) == 0:
            return True
        event = self._events.get((user_id, token))
        if event is None:
            return False
        turn_wait = asyncio.create_task(event.wait())
        cancel_wait = asyncio.create_task(cancel_event.wait())
        try:
            done, _ = await asyncio.wait(
                {turn_wait, cancel_wait}, return_when=asyncio.FIRST_COMPLETED
            )
        finally:
            for task in (turn_wait, cancel_wait):
                if not task.done():
                    task.cancel()
        if cancel_wait in done and cancel_event.is_set():
            return False
        return self.queue_position(user_id, token) == 0

    def release(self, user_id: str, token: str) -> None:
        tokens = self._active.get(user_id)
        if tokens and token in tokens:
            tokens.discard(token)
            if not tokens:
                self._active.pop(user_id, None)
        queue = self._waiting.get(user_id)
        if queue and token in queue:
            queue.remove(token)
            self._events.pop((user_id, token), None)
            if not queue:
                self._waiting.pop(user_id, None)
        self._promote(user_id)

    def _promote(self, user_id: str) -> None:
        queue = self._waiting.get(user_id)
        while queue and len(self._active.get(user_id, ())) < self._max_runs:
            token = queue.popleft()
            self._active.setdefault(user_id, set()).add(token)
            event = self._events.pop((user_id, token), None)
            if event is not None:
                event.set()
        if queue is not None and not queue:
            self._waiting.pop(user_id, None)
