import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class FeedbackIn(BaseModel):
    rating: int = Field(description="1 表示赞，-1 表示踩")
    comment: str | None = Field(default=None, max_length=1000)


class FeedbackOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    message_id: str
    rating: int
    comment: str | None = None
    created_at: datetime


class AdminFeedbackOut(FeedbackOut):
    user_id: uuid.UUID
