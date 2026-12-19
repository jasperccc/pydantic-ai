import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class EvalIn(BaseModel):
    label: str = Field(default="eval", max_length=200)
    model: str | None = Field(default=None, max_length=200)
    prompt_version: str | None = Field(default=None, max_length=50)
    cases: int = Field(default=0, ge=0)
    passed: int = Field(default=0, ge=0)
    score: float = Field(default=0.0, ge=0, le=1)
    avg_cost_usd: float = Field(default=0.0, ge=0)
    avg_duration_ms: float = Field(default=0.0, ge=0)
    details: dict[str, Any] = Field(default_factory=dict)


class EvalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    label: str
    model: str | None = None
    prompt_version: str | None = None
    cases: int = 0
    passed: int = 0
    score: float = 0.0
    avg_cost_usd: float = 0.0
    avg_duration_ms: float = 0.0
    details: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
