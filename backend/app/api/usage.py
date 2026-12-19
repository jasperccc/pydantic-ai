from fastapi import APIRouter, Depends, Query

from app.dependencies.auth import current_user, require_admin
from app.dependencies.services import get_usage_service
from app.models import User
from app.schemas.usage import AdminOverviewOut, UsageMeOut
from app.services.usage_service import UsageService

router = APIRouter(tags=["usage"])


@router.get("/usage/me", response_model=UsageMeOut)
async def my_usage(
    days: int = Query(default=30, ge=1, le=90),
    user: User = Depends(current_user),
    service: UsageService = Depends(get_usage_service),
):
    return await service.me(user.id, days)


@router.get("/admin/overview", response_model=AdminOverviewOut)
async def admin_overview(
    days: int = Query(default=30, ge=1, le=90),
    _: User = Depends(require_admin),
    service: UsageService = Depends(get_usage_service),
):
    return await service.overview(days)
