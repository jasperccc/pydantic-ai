import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class QuestionOptionOut(BaseModel):
    label: str
    description: str | None = None


class QuestionOut(BaseModel):
    header: str
    question: str
    multi_select: bool = False
    options: list[QuestionOptionOut] = Field(default_factory=list)


class PendingQuestionOut(BaseModel):
    request_id: str
    questions: list[QuestionOut] = Field(default_factory=list)


class AnswerItemIn(BaseModel):
    header: str
    selected: list[str] = Field(default_factory=list)
    custom_answer: str | None = Field(default=None, max_length=2000)


class AnswerIn(BaseModel):
    request_id: str | None = None
    answers: list[AnswerItemIn] = Field(default_factory=list)
    cancelled: bool = False


class AnswerOut(BaseModel):
    answered: bool


class RunStateOut(BaseModel):
    active: bool
    run_id: str | None = None
    status: str | None = None
    started_at: datetime | None = None
    last_activity_at: datetime | None = None
    tool_calls: int = 0
    text_chars: int = 0
    queue_position: int | None = None
    pending_user_text: str | None = None
    pending_question: PendingQuestionOut | None = None
    error_code: str | None = None
    error_message: str | None = None


class CancelOut(BaseModel):
    cancelled: bool


class CheckpointOut(BaseModel):
    step_index: int
    timestamp: datetime | None = None
    state: str | None = None
    message_count: int = 0


class RunOut(BaseModel):
    id: uuid.UUID
    status: str
    model: str
    prompt_version: str = "v1"
    steps: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0
    duration_ms: int | None = None
    error_code: str | None = None
    error_message: str | None = None
    created_at: datetime | None = None
    finished_at: datetime | None = None
    checkpoints: list[CheckpointOut] = Field(default_factory=list)


class ResumeIn(BaseModel):
    run_id: uuid.UUID | None = None
    prompt: str | None = Field(default=None, max_length=2000)


class ResumeOut(BaseModel):
    run_id: str
