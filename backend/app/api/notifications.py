import uuid

from fastapi import APIRouter, Depends, Query, Response

from app.dependencies.auth import current_user
from app.dependencies.services import get_notification_service
from app.models import User
from app.schemas.notification import NotificationListOut
from app.services.notification_service import NotificationService

router = APIRouter(tags=["notifications"])


@router.get("/notifications", response_model=NotificationListOut)
async def list_notifications(
    limit: int = Query(default=20, ge=1, le=100),
    user: User = Depends(current_user),
    service: NotificationService = Depends(get_notification_service),
):
    return await service.list(user.id, limit)


@router.post("/notifications/{notification_id}/read", status_code=204)
async def mark_notification_read(
    notification_id: uuid.UUID,
    user: User = Depends(current_user),
    service: NotificationService = Depends(get_notification_service),
):
    await service.mark_read(notification_id, user.id)
    return Response(status_code=204)


@router.post("/notifications/read-all", status_code=204)
async def mark_all_notifications_read(
    user: User = Depends(current_user),
    service: NotificationService = Depends(get_notification_service),
):
    await service.mark_all_read(user.id)
    return Response(status_code=204)
