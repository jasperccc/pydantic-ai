import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID | None = None
    title: str
    model: str
    status: str
    created_at: datetime
    updated_at: datetime
    last_run_at: datetime | None = None


class ConversationCreate(BaseModel):
    project_id: uuid.UUID | None = None


class ConversationUpdate(BaseModel):
    model: str


class UsageSummary(BaseModel):
    runs: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


class ConversationDetail(ConversationOut):
    usage: UsageSummary = Field(default_factory=UsageSummary)
