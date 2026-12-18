from dataclasses import dataclass


@dataclass(frozen=True)
class AgentDeps:
    """每次 run 传给 Agent 的依赖：目前只需要知道是谁在跑（用于按用户隔离预算）。"""

    user_id: str
