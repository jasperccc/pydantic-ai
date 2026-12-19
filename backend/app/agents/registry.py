import asyncio
from collections import OrderedDict
from collections.abc import Awaitable, Callable, MutableSet

from pydantic_ai import Agent
from pydantic_ai_harness.permissions import RememberedApproval

from app.agents.factory import build_agent
from app.agents.prompts import resolve_prompt
from app.core.config import settings
from app.harness.budget import DailyBudget
from app.sandbox.docker import DockerSandbox
from app.services.ask_user import AskUserBroker
from app.storage.local import LocalStorage

RememberedLoader = Callable[[str], Awaitable[MutableSet[RememberedApproval]]]


class AgentRegistry:
    """按会话缓存 Agent（有上限的 LRU），避免每次请求重复装配 capability。"""

    def __init__(
        self,
        storage: LocalStorage,
        budget: DailyBudget,
        sandbox: DockerSandbox,
        load_remembered: RememberedLoader | None = None,
        max_size: int = 100,
        step_store=None,
        ask_broker: AskUserBroker | None = None,
        memory_store=None,
    ) -> None:
        self._storage = storage
        self._budget = budget
        self._sandbox = sandbox
        self._load_remembered = load_remembered
        self._max_size = max_size
        self._step_store = step_store
        self._ask_broker = ask_broker
        self._memory_store = memory_store
        self._agents: OrderedDict[str, Agent] = OrderedDict()
        self._models: dict[str, str] = {}
        self._prompt_versions: dict[str, str] = {}
        self._remembered: dict[str, MutableSet[RememberedApproval]] = {}
        self._lock = asyncio.Lock()

    async def get(
        self,
        conversation_id: str,
        model: str | None = None,
        *,
        user_id: str | None = None,
        workspace_key: str | None = None,
    ) -> Agent:
        requested = model or settings.default_model
        prompt_version, instructions = resolve_prompt(user_id)
        async with self._lock:
            agent = self._agents.get(conversation_id)
            if (
                agent is not None
                and self._models.get(conversation_id) == requested
                and self._prompt_versions.get(conversation_id) == prompt_version
            ):
                self._agents.move_to_end(conversation_id)
                return agent
            if agent is not None:
                # 会话切换了模型/提示词版本：丢掉旧 Agent，重新装配
                self._agents.pop(conversation_id, None)
                self._remembered.pop(conversation_id, None)
            # 目录要在建容器前存在（卷子路径挂载要求子目录已存在），同时准备好沙箱可写权限
            # 加入项目的会话共享项目目录，否则用自己的会话目录
            target_key = workspace_key or conversation_id
            self._storage.ensure_workspace(target_key)
            remembered: MutableSet[RememberedApproval] = (
                await self._load_remembered(conversation_id)
                if self._load_remembered is not None
                else set()
            )
            self._remembered[conversation_id] = remembered
            build_kwargs = {"model": requested, "instructions": instructions}
            if self._step_store is not None:
                build_kwargs["step_store"] = self._step_store
            if self._ask_broker is not None:
                build_kwargs["ask_broker"] = self._ask_broker
            if self._memory_store is not None:
                build_kwargs["memory_store"] = self._memory_store
            agent = build_agent(
                self._sandbox.capability(target_key),
                self._budget,
                remembered,
                **build_kwargs,
            )
            self._agents[conversation_id] = agent
            self._models[conversation_id] = requested
            self._prompt_versions[conversation_id] = prompt_version
            while len(self._agents) > self._max_size:
                evicted, _ = self._agents.popitem(last=False)
                self._models.pop(evicted, None)
                self._prompt_versions.pop(evicted, None)
                self._remembered.pop(evicted, None)
            return agent

    def remember(self, conversation_id: str, entry: RememberedApproval) -> None:
        """用户选了“本次会话内总是允许”：立刻生效（当前 run 后续同类调用不再询问）。"""
        remembered = self._remembered.get(conversation_id)
        if remembered is not None:
            remembered.add(entry)

    def drop(self, conversation_id: str) -> None:
        self._agents.pop(conversation_id, None)
        self._models.pop(conversation_id, None)
        self._prompt_versions.pop(conversation_id, None)
        self._remembered.pop(conversation_id, None)
