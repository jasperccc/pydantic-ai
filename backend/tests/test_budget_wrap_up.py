from decimal import Decimal
from types import SimpleNamespace

import pytest
from pydantic_ai.messages import ModelResponse
from pydantic_ai.usage import RequestUsage

from app.agents.budget_wrap_up import BudgetWrapUp


def _response(cost: str, run_id: str = "run-1") -> ModelResponse:
    return ModelResponse(
        parts=[],
        usage=RequestUsage(cost=Decimal(cost)),
        run_id=run_id,
    )


def _ctx(run_cost: str, run_id: str = "run-1"):
    return SimpleNamespace(run_id=run_id, usage=SimpleNamespace(cost=Decimal(run_cost)))


def test_no_wrap_up_on_first_request():
    capability = BudgetWrapUp(reserve_usd=Decimal("0.01"))
    capability._remaining = Decimal("0.012")
    assert capability._budget_reached(_ctx("0"), []) is False


def test_wraps_up_when_projected_cost_eats_into_reserve():
    capability = BudgetWrapUp(reserve_usd=Decimal("0.01"))
    capability._remaining = Decimal("0.012")
    # 已花 0.0015 + 预估再来两次 2*0.001 = 0.0035 > 剩余 0.012 - 预留 0.01 = 0.002
    messages = [_response("0.001"), _response("0.001")]
    assert capability._budget_reached(_ctx("0.002"), messages) is True


def test_keeps_running_when_budget_is_ample():
    capability = BudgetWrapUp(reserve_usd=Decimal("0.01"))
    capability._remaining = Decimal("2.0")
    messages = [_response("0.001"), _response("0.001")]
    assert capability._budget_reached(_ctx("0.002"), messages) is False


def test_ignores_responses_from_other_runs():
    capability = BudgetWrapUp(reserve_usd=Decimal("0.01"))
    capability._remaining = Decimal("0.012")
    messages = [_response("0.5", run_id="old-run")]
    assert capability._budget_reached(_ctx("0"), messages) is False


@pytest.mark.asyncio
async def test_for_run_reads_remaining_for_current_user():
    class FakeBudget:
        def __init__(self):
            self.seen = []

        async def remaining_usd(self, user_id):
            self.seen.append(user_id)
            return Decimal("0.5")

    budget = FakeBudget()
    capability = BudgetWrapUp(budget=budget)
    ctx = SimpleNamespace(deps=SimpleNamespace(user_id="user-42"))
    copy = await capability.for_run(ctx)
    assert copy._remaining == Decimal("0.5")
    assert budget.seen == ["user-42"]
