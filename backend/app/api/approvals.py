import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Response

from app.dependencies.auth import current_user
from app.dependencies.services import get_approval_service
from app.models import User
from app.schemas.approval import PendingApprovalOut
from app.services.approval_service import ApprovalService

router = APIRouter(tags=["approvals"])


@router.get(
    "/conversations/{conversation_id}/approvals",
    response_model=list[PendingApprovalOut],
)
async def list_pending_approvals(
    conversation_id: uuid.UUID,
    user: User = Depends(current_user),
    service: ApprovalService = Depends(get_approval_service),
):
    rows = await service.list_pending(conversation_id, user.id)
    now = datetime.now(UTC)
    return [
        PendingApprovalOut(
            tool_call_id=row.tool_call_id,
            tool_name=row.tool_name,
            subject=row.subject,
            reason=row.reason,
            status=row.status,
            expires_at=row.expires_at,
            seconds_left=max(0, int((row.expires_at - now).total_seconds())),
        )
        for row in rows
    ]


@router.post(
    "/conversations/{conversation_id}/approvals/{tool_call_id}/remember",
    status_code=204,
)
async def remember_approval(
    conversation_id: uuid.UUID,
    tool_call_id: str,
    user: User = Depends(current_user),
    service: ApprovalService = Depends(get_approval_service),
):
    """用户点了“本次会话内总是允许”：先记下来，随后提交的批准会带 remember 语义。"""
    await service.remember(conversation_id, user.id, tool_call_id)
    return Response(status_code=204)
