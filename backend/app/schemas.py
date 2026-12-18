import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    model: str
    status: str
    created_at: datetime
    updated_at: datetime
    last_run_at: datetime | None = None


class UsageSummary(BaseModel):
    runs: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


class ConversationDetail(ConversationOut):
    usage: UsageSummary = Field(default_factory=UsageSummary)


class FileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    run_id: uuid.UUID | None
    kind: str
    path: str
    filename: str
    mime: str
    size_bytes: int
    created_at: datetime
    updated_at: datetime


class AppConfigOut(BaseModel):
    default_model: str
    max_upload_mb: int
    max_files_per_conversation: int
    max_total_upload_mb: int
    allowed_extensions: list[str]
    daily_budget_usd: float
