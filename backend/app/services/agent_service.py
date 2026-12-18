from decimal import Decimal
from pathlib import Path

from pydantic_ai import Agent, DeferredToolRequests
from pydantic_ai.capabilities import LocalWorkspace, WebFetch, WebSearch
from pydantic_ai.models import infer_model
from pydantic_ai.providers.deepseek import DeepSeekProvider
from pydantic_ai.models.deepseek import DeepSeekChatModel
from pydantic_ai_harness.coder import Coder
from pydantic_ai_harness.permissions import Permissions
from pydantic_ai_harness.spend_limits import Budget, SpendLimits

from app.agents.instructions import SYSTEM_INSTRUCTIONS
from app.config import settings


def build_model():
    name = settings.default_model
    provider_name, _, model_name = name.partition(":")
    if provider_name == "deepseek":
        provider = DeepSeekProvider(api_key=settings.deepseek_api_key, base_url=settings.deepseek_base_url)
        return DeepSeekChatModel(model_name or "deepseek-v4-pro", provider=provider)
    return infer_model(name)


def build_agent(workspace: Path, spend_store) -> Agent:
    return Agent(
        build_model(),
        output_type=[str, DeferredToolRequests],  # 审批挂起时 run 以 DeferredToolRequests 结束，等待用户批准/拒绝
        capabilities=[
            LocalWorkspace(workspace),
            Coder(),
            WebSearch(local=True),
            WebFetch(local=True),
            Permissions(mode="auto"),
            SpendLimits(
                budgets=[Budget(usd=Decimal(str(settings.daily_budget_usd)), window="day")],
                store=spend_store,
            ),
        ],
        instructions=SYSTEM_INSTRUCTIONS,
    )


_agents: dict[str, Agent] = {}


def get_agent(conversation_id: str, workspace: Path, spend_store) -> Agent:
    agent = _agents.get(conversation_id)
    if agent is None:
        agent = build_agent(workspace, spend_store)
        _agents[conversation_id] = agent
    return agent


def drop_agent(conversation_id: str) -> None:
    _agents.pop(conversation_id, None)
