from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.dependencies.database import get_db
from app.schemas.config import AppConfigOut
from app.utils.files import ALLOWED_EXTENSIONS

router = APIRouter(tags=["meta"])


@router.get("/health")
async def health(db: AsyncSession = Depends(get_db)):
    await db.execute(text("SELECT 1"))
    return {"status": "ok"}


@router.get("/config", response_model=AppConfigOut)
async def app_config():
    return AppConfigOut(
        default_model=settings.default_model,
        models=settings.model_options,
        max_upload_mb=settings.max_upload_mb,
        max_files_per_conversation=settings.max_files_per_conversation,
        max_total_upload_mb=settings.max_total_upload_mb,
        allowed_extensions=sorted(ALLOWED_EXTENSIONS),
        daily_budget_usd=settings.daily_budget_usd,
    )
