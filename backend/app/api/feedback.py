import uuid

from fastapi import APIRouter, Depends, Query

from app.dependencies.auth import current_user, require_admin
from app.dependencies.services import get_feedback_service
from app.models import User
from app.schemas.feedback import AdminFeedbackOut, FeedbackIn, FeedbackOut
from app.services.feedback_service import FeedbackService

router = APIRouter(tags=["feedback"])


@router.post(
    "/conversations/{conversation_id}/messages/{message_id}/feedback",
    response_model=FeedbackOut,
    status_code=201,
)
async def submit_feedback(
    conversation_id: uuid.UUID,
    message_id: str,
    body: FeedbackIn,
    user: User = Depends(current_user),
    service: FeedbackService = Depends(get_feedback_service),
):
    return await service.submit(
        conversation_id,
        user.id,
        message_id=message_id[:200],
        rating=body.rating,
        comment=body.comment,
    )


@router.get("/feedback", response_model=list[AdminFeedbackOut])
async def list_feedback(
    rating: int | None = Query(default=None, ge=-1, le=1),
    limit: int = Query(default=100, ge=1, le=500),
    _: User = Depends(require_admin),
    service: FeedbackService = Depends(get_feedback_service),
):
    return await service.list_recent(rating=rating, limit=limit)
