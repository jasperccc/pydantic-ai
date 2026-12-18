from datetime import datetime

from pydantic import BaseModel


class PendingApprovalOut(BaseModel):
    tool_call_id: str
    tool_name: str
    subject: str
    reason: str
    status: str
    expires_at: datetime
    seconds_left: int
