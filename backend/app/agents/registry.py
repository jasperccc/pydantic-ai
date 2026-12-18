import asyncio
from collections import OrderedDict

from pydantic_ai import Agent

from app.agents.factory import build_agent
from app.harness.budget import DailyBudget
from app.storage.local import LocalStorage


class AgentRegistry:
    """按会话缓存 Agent（有上限的 LRU），避免每次请求重复装配 capability。"""

    def __init__(
        self, storage: LocalStorage, budget: DailyBudget, max_size: int = 100
    ) -> None:
        self._storage = storage
        self._budget = budget
        self._max_size = max_size
        self._agents: OrderedDict[str, Agent] = OrderedDict()
        self._lock = asyncio.Lock()

    async def get(self, conversation_id: str) -> Agent:
        async with self._lock:
            agent = self._agents.get(conversation_id)
            if agent is not None:
                self._agents.move_to_end(conversation_id)
                return agent
            self._storage.ensure_workspace(conversation_id)
            agent = build_agent(
                self._storage.workspace_path(conversation_id), self._budget
            )
            self._agents[conversation_id] = agent
            while len(self._agents) > self._max_size:
                self._agents.popitem(last=False)
            return agent

    def drop(self, conversation_id: str) -> None:
        self._agents.pop(conversation_id, None)
