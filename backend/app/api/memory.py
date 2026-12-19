from fastapi import APIRouter, Depends, Query, Response

from app.dependencies.auth import current_user
from app.dependencies.services import get_memory_service
from app.models import User
from app.services.memory_service import MemoryService

router = APIRouter(tags=["memory"])


@router.get("/memory")
async def list_memory(
    user: User = Depends(current_user),
    service: MemoryService = Depends(get_memory_service),
):
    """查看 Agent 跨会话记住的用户偏好（可逐条删除）。"""
    return await service.list(str(user.id))


@router.delete("/memory", status_code=204)
async def delete_memory(
    path: str = Query(min_length=1),
    user: User = Depends(current_user),
    service: MemoryService = Depends(get_memory_service),
):
    await service.delete(str(user.id), path)
    return Response(status_code=204)
