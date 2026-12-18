from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.harness.budget import DailyBudget


class FakeSpendLimits:
    def __init__(self, statuses):
        self._statuses = statuses
        self.scopes = []

    async def status(self, *, scope=None):
        self.scopes.append(scope)
        return self._statuses


def _status(window="day", spent="0.25", limit="2.0"):
    return SimpleNamespace(
        budget=SimpleNamespace(window=window),
        usd_limit=Decimal(limit) if limit else None,
        spent=SimpleNamespace(usd=Decimal(spent)),
    )


@pytest.mark.asyncio
async def test_remaining_subtracts_spent_from_daily_budget():
    limits = FakeSpendLimits([_status()])
    budget = DailyBudget(limits, Decimal("2.0"))
    assert await budget.remaining_usd("user-1") == Decimal("1.75")
    assert limits.scopes == ["user-1"]


@pytest.mark.asyncio
async def test_remaining_never_negative():
    budget = DailyBudget(FakeSpendLimits([_status(spent="2.5")]), Decimal("2.0"))
    assert await budget.remaining_usd("user-1") == Decimal(0)


@pytest.mark.asyncio
async def test_remaining_defaults_to_budget_without_daily_status():
    budget = DailyBudget(FakeSpendLimits([]), Decimal("2.0"))
    assert await budget.remaining_usd("user-1") == Decimal("2.0")
