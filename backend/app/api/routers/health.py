from fastapi import APIRouter, Depends

from app.api.deps import get_uow
from app.api.schemas import AppConfigOut
from app.application.ports import UnitOfWork
from app.core.config import settings
from app.domain.files import ALLOWED_EXTENSIONS

router = APIRouter(tags=["meta"])


@router.get("/health")
async def health(uow: UnitOfWork = Depends(get_uow)):
    await uow.ping()
    return {"status": "ok"}


@router.get("/config", response_model=AppConfigOut)
async def app_config():
    return AppConfigOut(
        default_model=settings.default_model,
        max_upload_mb=settings.max_upload_mb,
        max_files_per_conversation=settings.max_files_per_conversation,
        max_total_upload_mb=settings.max_total_upload_mb,
        allowed_extensions=sorted(ALLOWED_EXTENSIONS),
        daily_budget_usd=settings.daily_budget_usd,
    )
