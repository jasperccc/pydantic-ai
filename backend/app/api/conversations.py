import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic_ai.ui.vercel_ai import VercelAIAdapter
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user
from app.db import get_session
from app.models import User
from app.schemas import ConversationDetail, ConversationOut
from app.services import agent_service, conversation_service, workspace_service

logger = logging.getLogger(__name__)
router = APIRouter(tags=["conversations"])


def _not_found() -> HTTPException:
    return HTTPException(status_code=404, detail={"code": "conversation_not_found", "message": "会话不存在"})


@router.get("/conversations", response_model=list[ConversationOut])
async def list_conversations(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    return await conversation_service.list_conversations(session, user.id)


@router.post("/conversations", response_model=ConversationDetail, status_code=201)
async def create_conversation(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    conv = await conversation_service.create_conversation(session, user.id)
    return ConversationDetail.model_validate(conv)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(
    conversation_id: uuid.UUID,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    conv = await conversation_service.get_conversation(session, conversation_id, user.id)
    if conv is None:
        raise _not_found()
    usage = await conversation_service.usage_summary(session, conversation_id)
    detail = ConversationDetail.model_validate(conv)
    detail.usage = usage
    return detail


@router.get("/conversations/{conversation_id}/messages")
async def get_conversation_messages(
    conversation_id: uuid.UUID,
    request: Request,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    """把服务端保存的历史转成 AI SDK 的 UIMessage 列表，用于刷新/切换会话后恢复界面。"""
    conv = await conversation_service.get_conversation(session, conversation_id, user.id)
    if conv is None:
        raise _not_found()
    store = request.app.state.conversation_store
    loaded = await store.load(str(conversation_id), scope=str(user.id))
    if loaded is None:
        return []
    ui_messages = VercelAIAdapter.dump_messages(loaded.messages, sdk_version=6)
    return [m.model_dump(mode="json", by_alias=True, exclude_none=True) for m in ui_messages]


@router.delete("/conversations/{conversation_id}", status_code=204)
async def delete_conversation(
    conversation_id: uuid.UUID,
    request: Request,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    conv = await conversation_service.get_conversation(session, conversation_id, user.id)
    if conv is None:
        raise _not_found()
    store = request.app.state.conversation_store
    try:
        await store.delete(str(conversation_id), scope=str(user.id))
    except Exception:
        logger.warning("conversation store delete failed for %s", conversation_id, exc_info=True)
    agent_service.drop_agent(str(conversation_id))
    await session.delete(conv)
    await session.commit()
    workspace_service.delete_workspace(str(conversation_id))
    return Response(status_code=204)
