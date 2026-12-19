from pydantic import BaseModel, Field


class UsageTotalsOut(BaseModel):
    runs: int = 0
    succeeded: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    avg_duration_ms: float = 0.0


class PlatformTotalsOut(UsageTotalsOut):
    active_users: int = 0
    users: int = 0


class UsageBreakdownOut(BaseModel):
    model: str = ""
    prompt_version: str = "v1"
    runs: int = 0
    succeeded: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    avg_duration_ms: float = 0.0
    avg_cost_usd: float = 0.0


class DailyUsageOut(BaseModel):
    day: str
    runs: int = 0
    cost_usd: float = 0.0
    tokens: int = 0


class UsageMeOut(BaseModel):
    days: int
    totals: UsageTotalsOut
    breakdown: list[UsageBreakdownOut] = Field(default_factory=list)
    daily: list[DailyUsageOut] = Field(default_factory=list)
    daily_budget_usd: float = 0.0


class TopUserOut(BaseModel):
    user_id: str
    email: str | None = None
    display_name: str | None = None
    runs: int = 0
    cost_usd: float = 0.0
    avg_duration_ms: float = 0.0


class AdminOverviewOut(BaseModel):
    days: int
    totals: PlatformTotalsOut
    breakdown: list[UsageBreakdownOut] = Field(default_factory=list)
    top_users: list[TopUserOut] = Field(default_factory=list)
    alerts: list[str] = Field(default_factory=list)
