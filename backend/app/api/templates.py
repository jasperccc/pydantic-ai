from fastapi import APIRouter, Depends

from app.dependencies.auth import current_user
from app.models import User
from app.services.templates import list_templates

router = APIRouter(tags=["templates"])


@router.get("/templates")
async def get_templates(_: User = Depends(current_user)):
    """内置任务模板：新用户选一个模板即可开始第一个任务。"""
    return list_templates()
