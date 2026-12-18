from fastapi import APIRouter, Depends

from app.dependencies.auth import current_user
from app.dependencies.services import get_audit_service
from app.models import User
from app.schemas.audit import AuditLogOut
from app.services.audit_service import AuditService

router = APIRouter(tags=["audit"])


@router.get("/audit-logs", response_model=list[AuditLogOut])
async def list_audit_logs(
    limit: int = 100,
    user: User = Depends(current_user),
    service: AuditService = Depends(get_audit_service),
):
    return await service.list_for_user(user.id, limit=min(max(limit, 1), 500))
