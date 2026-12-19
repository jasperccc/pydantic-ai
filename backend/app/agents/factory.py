from __future__ import annotations

import logging
from decimal import Decimal
from typing import TYPE_CHECKING

from pydantic_ai import Agent, DeferredToolRequests
from pydantic_ai.capabilities import WebFetch, WebSearch
from pydantic_ai.models import infer_model
from pydantic_ai.models.deepseek import DeepSeekChatModel
from pydantic_ai.models.fallback import FallbackModel
from pydantic_ai.providers.deepseek import DeepSeekProvider
from pydantic_ai_harness.ask_user import AskUser
from pydantic_ai_harness.coder import Coder
from pydantic_ai_harness.docker_container import DockerContainer
from pydantic_ai_harness.memory import Memory
from pydantic_ai_harness.report_tool_errors import ReportToolErrors
from pydantic_ai_harness.spend_limits import Budget, SpendLimits
from pydantic_ai_harness.step_persistence import StepPersistence

from app.agents.budget_wrap_up import BudgetWrapUp
from app.agents.guardrails import (
    build_input_guardrail,
    build_output_guardrail,
    build_prompt_injection_defender,
    build_tool_guardrail,
)
from app.agents.instructions import SYSTEM_INSTRUCTIONS
from app.agents.permissions import build_permissions
from app.core.config import settings
from app.harness.budget import DailyBudget
from app.services.ask_user import AskUserBroker

if TYPE_CHECKING:
    from collections.abc import MutableSet

    from pydantic_ai_harness.permissions import RememberedApproval


logger = logging.getLogger(__name__)


def _build_single_model(name: str):
    provider_name, _, model_name = name.partition(":")
    if provider_name == "deepseek":
        provider = DeepSeekProvider(
            api_key=settings.deepseek_api_key, base_url=settings.deepseek_base_url
        )
        return DeepSeekChatModel(model_name or "deepseek-v4-pro", provider=provider)
    return infer_model(name)


def build_model(name: str | None = None):
    """默认模型 + 可选回退模型（FALLBACK_MODEL）：主模型超时/限流等 API 错误时自动切回退。"""
    requested = name or settings.default_model
    primary = _build_single_model(requested)
    fallback = settings.fallback_model.strip()
    if fallback and fallback != requested:
        try:
            return FallbackModel(primary, _build_single_model(fallback))
        except Exception:
            logger.warning("构建回退模型 %s 失败，只用主模型", fallback, exc_info=True)
    return primary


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


def build_agent(
    workspace: DockerContainer,
    budget: DailyBudget,
    remembered: MutableSet[RememberedApproval] | None = None,
    model: str | None = None,
    step_store=None,
    ask_broker: AskUserBroker | None = None,
    memory_store=None,
    instructions: str | None = None,
) -> Agent:
    broker = ask_broker or AskUserBroker()
    capabilities = []
    if step_store is not None:
        # 每一步（工具周期结束、模型响应前）落检查点：失败/重启后可以从检查点继续或分叉
        capabilities.append(StepPersistence(store=step_store, capture_frontier=True))
    # 模型需要用户做选择时调用 ask_user_question，answerer 在进程内等待前端提交答案
    capabilities.append(AskUser(answerer=broker.ask))
    if memory_store is not None:
        # 跨会话记忆：按用户命名空间隔离，模型可读写/搜索自己的笔记
        capabilities.append(
            Memory(
                store=memory_store,
                namespace=lambda ctx: str(ctx.deps.user_id),
                heading="用户记忆",
                max_tokens=1500,
            )
        )
    capabilities.extend(
        [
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
            # 权限规则：只读命令放行，危险命令/装包/联网下载/git push 走审批；remembered 存“本次会话总是允许”
            build_permissions(remembered),
            # 安全加固（G4）：提示词/工具结果/最终答复里的密钥脱敏，工具结果里的提示注入拦截
            build_input_guardrail(),
            build_output_guardrail(),
            build_tool_guardrail(),
            build_prompt_injection_defender(),
            # 工具抛异常（比如联网搜索超时）变成失败的工具结果交给模型换办法，不打断整轮对话
            ReportToolErrors(),
            budget.spend_limits,
        ]
    )
    return Agent(
        build_model(model),
        output_type=[
            str,
            DeferredToolRequests,
        ],  # 审批挂起时 run 以 DeferredToolRequests 结束，等待用户批准/拒绝
        capabilities=capabilities,
        instructions=instructions or SYSTEM_INSTRUCTIONS,
        retries=settings.model_retries,
    )
