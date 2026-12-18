import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class SignedDownloadOut(BaseModel):
    url: str
    expires_at: datetime
    expires_in: int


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
