from fastapi import APIRouter, Depends, Query

from app.dependencies.auth import require_admin
from app.dependencies.services import get_eval_service
from app.models import User
from app.schemas.eval import EvalIn, EvalOut
from app.services.eval_service import EvalService

router = APIRouter(tags=["evals"])


@router.post("/evals", response_model=EvalOut, status_code=201)
async def record_eval(
    body: EvalIn,
    _: User = Depends(require_admin),
    service: EvalService = Depends(get_eval_service),
):
    """记录一次评测回归结果（由 scripts/eval_suite.py 或管理员手动写入）。"""
    return await service.record(body.model_dump())


@router.get("/evals", response_model=list[EvalOut])
async def list_evals(
    limit: int = Query(default=50, ge=1, le=200),
    _: User = Depends(require_admin),
    service: EvalService = Depends(get_eval_service),
):
    return await service.list_recent(limit)
