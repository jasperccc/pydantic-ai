from decimal import Decimal

from pydantic_ai_harness.spend_limits import SpendLimits


class DailyBudget:
    """把 SpendLimits 的每日计数器读成“今天还剩多少钱”。

    SpendLimits 是硬闸门（花完就拒绝下一次请求）；这里读出的剩余额度供两处使用：
    `ChatService.begin()` 在剩余不足 `MIN_RUN_BUDGET_USD` 时直接拒绝新消息（429），
    `BudgetWrapUp` 在 run 内据此软预测并触发 `WrapUpAtLimits` 总结收尾。
    """

    def __init__(self, spend_limits: SpendLimits, budget_usd: Decimal) -> None:
        self._spend_limits = spend_limits
        self._budget_usd = budget_usd

    @property
    def budget_usd(self) -> Decimal:
        return self._budget_usd

    @property
    def spend_limits(self) -> SpendLimits:
        return self._spend_limits

    async def remaining_usd(self, user_id: str) -> Decimal:
        statuses = await self._spend_limits.status(scope=user_id)
        for status in statuses:
            if status.budget.window == "day" and status.usd_limit is not None:
                spent = status.spent.usd
                remaining = self._budget_usd - spent
                return remaining if remaining > 0 else Decimal(0)
        return self._budget_usd
