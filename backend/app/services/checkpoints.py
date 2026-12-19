"""检查点读取：从 StepPersistence 的某个 run 取回可继续的消息历史。"""

from __future__ import annotations

from typing import Any

from pydantic_ai.messages import ModelMessage
from pydantic_ai_harness.step_persistence import continue_run

from app.core.exceptions import CheckpointNotFound

DEFAULT_RESUME_PROMPT = "（从检查点继续）请接着上次中断的地方完成任务。"


async def load_checkpoint(store: Any | None, run_id: str) -> list[ModelMessage]:
    """取回最近一个可继续的快照。

    有未决的工具副作用（started 但没有终态）时不使用 interrupted 快照，避免重复执行不确定的调用；
    否则允许从 interrupted 前沿继续，尽量少重跑。
    """
    if store is None:
        raise CheckpointNotFound()
    try:
        unresolved = await store.list_unresolved_tool_effects(run_id=run_id)
    except Exception:  # noqa: BLE001 - 存储异常/表还没建：按没有检查点处理
        unresolved = []
    try:
        history = await continue_run(
            store, run_id=run_id, include_interrupted=not unresolved
        )
    except LookupError as exc:
        raise CheckpointNotFound() from exc
    if not history:
        raise CheckpointNotFound()
    return history
