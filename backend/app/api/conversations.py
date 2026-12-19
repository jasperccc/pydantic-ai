import uuid

from fastapi import APIRouter, Depends, Response

from app.dependencies.auth import current_user
from app.dependencies.services import get_conversation_service
from app.models import User
from app.schemas.conversation import (
    ConversationCreate,
    ConversationDetail,
    ConversationOut,
    ConversationUpdate,
    UsageSummary,
)
from app.schemas.run import RunOut
from app.services.conversation_service import ConversationService

router = APIRouter(tags=["conversations"])


@router.get("/conversations", response_model=list[ConversationOut])
async def list_conversations(
    user: User = Depends(current_user),
    service: ConversationService = Depends(get_conversation_service),
):
    return await service.list(user.id)


@router.post("/conversations", response_model=ConversationDetail, status_code=201)
async def create_conversation(
    body: ConversationCreate | None = None,
    user: User = Depends(current_user),
    service: ConversationService = Depends(get_conversation_service),
):
    conversation = await service.create(
        user.id, project_id=body.project_id if body else None
    )
    return ConversationDetail.model_validate(conversation)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(
    conversation_id: uuid.UUID,
    user: User = Depends(current_user),
    service: ConversationService = Depends(get_conversation_service),
):
    conversation, totals = await service.get_detail(conversation_id, user.id)
    detail = ConversationDetail.model_validate(conversation)
    detail.usage = UsageSummary(
        runs=totals.runs,
        input_tokens=totals.input_tokens,
        output_tokens=totals.output_tokens,
        cost_usd=totals.cost_usd,
    )
    return detail


@router.patch("/conversations/{conversation_id}", response_model=ConversationOut)
async def update_conversation(
    conversation_id: uuid.UUID,
    body: ConversationUpdate,
    user: User = Depends(current_user),
    service: ConversationService = Depends(get_conversation_service),
):
    return await service.update_model(conversation_id, user.id, body.model)


@router.get("/conversations/{conversation_id}/messages")
async def get_conversation_messages(
    conversation_id: uuid.UUID,
    user: User = Depends(current_user),
    service: ConversationService = Depends(get_conversation_service),
):
    """把服务端保存的历史转成 AI SDK 的 UIMessage 列表，用于刷新/切换会话后恢复界面。"""
    return await service.messages(conversation_id, user.id)


@router.get("/conversations/{conversation_id}/runs", response_model=list[RunOut])
async def list_conversation_runs(
    conversation_id: uuid.UUID,
    limit: int = 20,
    user: User = Depends(current_user),
    service: ConversationService = Depends(get_conversation_service),
):
    """运行历史与检查点，用于多 run 历史面板、从检查点继续/分叉。"""
    return await service.list_runs(conversation_id, user.id, limit)


@router.post(
    "/conversations/{conversation_id}/runs/{run_id}/fork",
    response_model=ConversationDetail,
    status_code=201,
)
async def fork_conversation_run(
    conversation_id: uuid.UUID,
    run_id: uuid.UUID,
    user: User = Depends(current_user),
    service: ConversationService = Depends(get_conversation_service),
):
    """从某个检查点分叉出新会话（复制历史消息，不复制工作区文件）。"""
    conversation = await service.fork_from_checkpoint(conversation_id, user.id, run_id)
    return ConversationDetail.model_validate(conversation)


@router.delete("/conversations/{conversation_id}", status_code=204)
async def delete_conversation(
    conversation_id: uuid.UUID,
    user: User = Depends(current_user),
    service: ConversationService = Depends(get_conversation_service),
):
    await service.delete(conversation_id, user.id)
    return Response(status_code=204)
