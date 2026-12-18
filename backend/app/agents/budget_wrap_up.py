from __future__ import annotations

from dataclasses import dataclass, field, replace
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from pydantic_ai.messages import ModelMessage, ModelResponse
from pydantic_ai_harness.wrap_up_at_limits import WrapUpAtLimits

from app.harness.budget import DailyBudget

if TYPE_CHECKING:
    from pydantic_ai import RunContext

# 收尾预留：每日预算还剩这么多时就开始收尾，留给模型最后一次总结答复（含推理）的花费。
# 不把预算塞进 UsageLimits.cost_limit，因为 core 会在答复之后拿实际花费和 cost_limit 比较，
# 推理模型的总结答复通常比前一次工具调用贵，会被误判成超限、连答复一起丢掉。
DEFAULT_RESERVE_USD = Decimal("0.01")


@dataclass
class BudgetWrapUp(WrapUpAtLimits):
    """WrapUpAtLimits + 每日预算：本次 run 快把当天预算花完时，让最后一次请求总结收尾。

    判定口径与 WrapUpAtLimits 一致：当前 run 已花 + 预估再跑两步 > 剩余预算 - 收尾预留。
    SpendLimits 仍是每日硬闸门，正常情况下还没撞到它就已经由这里收尾了。
    """

    budget: DailyBudget | None = field(default=None, kw_only=True)
    reserve_usd: Decimal = field(default=DEFAULT_RESERVE_USD, kw_only=True)

    _remaining: Decimal | None = field(
        default=None, init=False, repr=False, compare=False
    )

    async def for_run(self, ctx: RunContext[Any]) -> BudgetWrapUp:
        """每次 run 拿一份新副本，并记下开跑时的当日剩余预算。"""
        copy = replace(self)
        if self.budget is not None and ctx.deps is not None:
            copy._remaining = await self.budget.remaining_usd(ctx.deps.user_id)
        return copy

    def _wrap_up_reason(self, ctx: RunContext[Any], messages: list[ModelMessage]):
        reason = super()._wrap_up_reason(ctx, messages)
        if reason is not None:
            return reason
        return "cost_limit" if self._budget_reached(ctx, messages) else None

    def _budget_reached(
        self, ctx: RunContext[Any], messages: list[ModelMessage]
    ) -> bool:
        if self._remaining is None:
            return False
        responses = [
            message
            for message in messages
            if isinstance(message, ModelResponse)
            and message.run_id == ctx.run_id
            and message.usage.cost is not None
        ]
        if not responses:
            return False  # 第一步先正常跑；开跑前已校验过剩余预算够一轮
        costs = [message.usage.cost for message in responses]
        last = costs[-1]
        growth = (
            max(costs[-1] - costs[-2], Decimal(0)) if len(costs) > 1 else Decimal(0)
        )
        projected = 2 * last + 3 * growth
        spent = ctx.usage.cost or Decimal(0)
        return spent + projected > self._remaining - self.reserve_usd
