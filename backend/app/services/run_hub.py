"""运行事件总线：把一次 run 的 SSE 输出从 HTTP 请求里解耦出来。

后台任务把 agent 流编码成 SSE 分片后写进 ActiveRun 的缓冲，HTTP 响应只是订阅这个缓冲。
客户端断开只会退订，不会中断 run；重新打开页面可以订阅同一 run 继续看进度。
单进程内存实现（阶段 3 单机）；多实例时换成 Redis Stream / run_events 表。
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import UTC, datetime

from pydantic_ai import CancellationToken

logger = logging.getLogger(__name__)

# 已结束的 run 保留在内存里供短时间内的状态查询/重放，超过上限就丢最早的
MAX_FINISHED_RUNS = 100


@dataclass
class ActiveRun:
    run_id: str
    conversation_id: str
    user_id: str
    status: str = "running"  # queued | running | succeeded | failed | cancelled
    started_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    finished_at: datetime | None = None
    last_activity_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    token: CancellationToken = field(default_factory=CancellationToken)
    cancel_event: asyncio.Event = field(default_factory=asyncio.Event)
    chunks: list[bytes] = field(default_factory=list)
    subscribers: set[asyncio.Queue[None]] = field(default_factory=set)
    task: asyncio.Task | None = None
    tool_calls: int = 0
    text_chars: int = 0
    user_text: str = ""

    @property
    def active(self) -> bool:
        return self.status in ("queued", "running")


class RunHub:
    def __init__(self) -> None:
        self._runs: dict[str, ActiveRun] = {}
        self._by_conversation: dict[str, str] = {}

    def create(
        self,
        *,
        run_id: str,
        conversation_id: str,
        user_id: str,
        queued: bool = False,
        user_text: str = "",
    ) -> ActiveRun:
        run = ActiveRun(
            run_id=run_id,
            conversation_id=conversation_id,
            user_id=user_id,
            status="queued" if queued else "running",
            user_text=user_text,
        )
        self._runs[run_id] = run
        self._by_conversation[conversation_id] = run_id
        return run

    def get(self, run_id: str) -> ActiveRun | None:
        return self._runs.get(run_id)

    def latest_for_conversation(self, conversation_id: str) -> ActiveRun | None:
        run_id = self._by_conversation.get(conversation_id)
        return self._runs.get(run_id) if run_id else None

    def active_for_conversation(self, conversation_id: str) -> ActiveRun | None:
        run = self.latest_for_conversation(conversation_id)
        return run if run is not None and run.active else None

    def set_status(self, run_id: str, status: str) -> None:
        run = self._runs.get(run_id)
        if run is None:
            return
        run.status = status
        run.last_activity_at = datetime.now(UTC)
        if not run.active:
            run.finished_at = datetime.now(UTC)
        self._wake(run)

    def publish(self, run_id: str, chunk: str | bytes) -> None:
        run = self._runs.get(run_id)
        if run is None:
            return
        data = chunk.encode("utf-8") if isinstance(chunk, str) else chunk
        run.chunks.append(data)
        run.last_activity_at = datetime.now(UTC)
        _track_progress(run, data)
        self._wake(run)

    def _wake(self, run: ActiveRun) -> None:
        for queue in list(run.subscribers):
            try:
                queue.put_nowait(None)
            except asyncio.QueueFull:  # pragma: no cover - unbounded queues
                pass

    async def subscribe(self, run_id: str, after: int = 0) -> AsyncIterator[bytes]:
        """从第 after 个分片开始重放缓冲，然后跟随实时分片直到 run 结束。"""
        run = self._runs.get(run_id)
        if run is None:
            return
        queue: asyncio.Queue[None] = asyncio.Queue()
        run.subscribers.add(queue)
        sent = max(0, after)
        try:
            while True:
                while sent < len(run.chunks):
                    yield run.chunks[sent]
                    sent += 1
                if not run.active:
                    return
                await queue.get()
        finally:
            run.subscribers.discard(queue)

    def cancel(self, conversation_id: str) -> ActiveRun | None:
        run = self.active_for_conversation(conversation_id)
        if run is None:
            return None
        run.cancel_event.set()
        run.token.cancel()
        self._wake(run)
        return run

    def finish(self, run_id: str, status: str) -> None:
        run = self._runs.get(run_id)
        if run is None:
            return
        if run.status in ("succeeded", "failed", "cancelled") and run.finished_at:
            return
        run.status = status
        run.finished_at = datetime.now(UTC)
        self._wake(run)
        self._prune()

    def discard_conversation(self, conversation_id: str) -> None:
        """删除会话时调用：取消进行中的 run 并清掉映射。"""
        run = self.active_for_conversation(conversation_id)
        if run is not None:
            run.cancel_event.set()
            run.token.cancel()
            run.status = "cancelled"
            run.finished_at = datetime.now(UTC)
            self._wake(run)
        self._by_conversation.pop(conversation_id, None)

    def _prune(self) -> None:
        finished = [r for r in self._runs.values() if not r.active]
        if len(finished) <= MAX_FINISHED_RUNS:
            return
        finished.sort(key=lambda r: r.finished_at or r.started_at)
        for run in finished[: len(finished) - MAX_FINISHED_RUNS]:
            self._runs.pop(run.run_id, None)
            if self._by_conversation.get(run.conversation_id) == run.run_id:
                self._by_conversation.pop(run.conversation_id, None)


def _track_progress(run: ActiveRun, data: bytes) -> None:
    """轻量统计 SSE 分片里的文本增量和工具调用，给“后台运行中”的进度提示用。"""
    text = data.decode("utf-8", errors="ignore")
    for line in text.splitlines():
        if not line.startswith("data: "):
            continue
        payload = line[6:].strip()
        if not payload or payload == "[DONE]":
            continue
        try:
            event = json.loads(payload)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        kind = event.get("type")
        if kind == "text-delta":
            delta = event.get("delta") or event.get("textDelta") or ""
            if isinstance(delta, str):
                run.text_chars += len(delta)
        elif kind in ("tool-output-available", "tool-output-error"):
            run.tool_calls += 1
