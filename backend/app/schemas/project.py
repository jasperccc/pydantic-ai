import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=500)


class ProjectUpdate(BaseModel):
    archived: bool | None = None
    name: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=500)


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    archived: bool
    name: str
    description: str | None = None
    created_at: datetime
    updated_at: datetime


class ProjectSummary(ProjectOut):
    conversation_count: int = 0
