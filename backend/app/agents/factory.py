from decimal import Decimal

from pydantic_ai import Agent, DeferredToolRequests
from pydantic_ai.capabilities import WebFetch, WebSearch
from pydantic_ai.models import infer_model
from pydantic_ai.models.deepseek import DeepSeekChatModel
from pydantic_ai.providers.deepseek import DeepSeekProvider
from pydantic_ai_harness.coder import Coder
from pydantic_ai_harness.docker_container import DockerContainer
from pydantic_ai_harness.permissions import Permissions
from pydantic_ai_harness.report_tool_errors import ReportToolErrors
from pydantic_ai_harness.spend_limits import Budget, SpendLimits

from app.agents.budget_wrap_up import BudgetWrapUp
from app.agents.instructions import SYSTEM_INSTRUCTIONS
from app.core.config import settings
from app.harness.budget import DailyBudget


def build_model():
    name = settings.default_model
    provider_name, _, model_name = name.partition(":")
    if provider_name == "deepseek":
        provider = DeepSeekProvider(
            api_key=settings.deepseek_api_key, base_url=settings.deepseek_base_url
        )
        return DeepSeekChatModel(model_name or "deepseek-v4-pro", provider=provider)
    return infer_model(name)


def build_spend_limits(spend_store) -> SpendLimits:
    """每用户每日预算：按 deps.user_id 分桶、跨 run 累计，花完后再发请求会被拒绝。整个进程共用一个实例。"""
    return SpendLimits(
        budgets=[
            Budget(
                usd=Decimal(str(settings.daily_budget_usd)),
                window="day",
                scope=lambda ctx: ctx.deps.user_id,
            ),
        ],
        store=spend_store,
    )


def build_agent(workspace: DockerContainer, budget: DailyBudget) -> Agent:
    return Agent(
        build_model(),
        output_type=[
            str,
            DeferredToolRequests,
        ],  # 审批挂起时 run 以 DeferredToolRequests 结束，等待用户批准/拒绝
        capabilities=[
            # 沙箱容器：命令与文件工具都在容器里执行，工作区目录挂载到 /workspace
            workspace,
            # 自带 WrapUpAtLimits 的收尾机制：步数上限（request_limit）和每日预算（BudgetWrapUp）都会让最后一次请求总结收尾
            Coder(
                wrap_up_at_limits=BudgetWrapUp(
                    budget=budget,
                    reserve_usd=Decimal(str(settings.budget_reserve_usd)),
                )
            ),
            WebSearch(local=True),
            WebFetch(local=True),
            Permissions(mode="auto"),
            # 工具抛异常（比如联网搜索超时）变成失败的工具结果交给模型换办法，不打断整轮对话
            ReportToolErrors(),
            budget.spend_limits,
        ],
        instructions=SYSTEM_INSTRUCTIONS,
    )
