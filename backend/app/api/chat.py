import logging
import uuid

from fastapi import APIRouter, Depends, Request
from pydantic_ai import UsageLimits
from pydantic_ai.ui.vercel_ai import VercelAIAdapter
from starlette.responses import StreamingResponse

from app.core.exceptions import AppError, RunStartFailed
from app.dependencies.auth import current_user
from app.dependencies.services import get_chat_service
from app.models import User
from app.services.chat_service import ChatService

logger = logging.getLogger(__name__)
router = APIRouter(tags=["chat"])


@router.post("/conversations/{conversation_id}/chat")
async def chat(
    conversation_id: uuid.UUID,
    request: Request,
    user: User = Depends(current_user),
    chat_service: ChatService = Depends(get_chat_service),
):
    session = await chat_service.begin(conversation_id, user.id)
    try:
        response = await VercelAIAdapter.dispatch_request(
            request,
            agent=session.agent,
            deps=session.deps,
            sdk_version=6,
            conversation_store=session.conversation_store,
            conversation_scope=str(user.id),
            conversation_id=str(conversation_id),
            workspace=session.workspace,  # 旧容器 ref 就挂回去，否则 'new' 由 DockerContainer 新建
            usage_limits=UsageLimits(request_limit=chat_service.request_limit),
            on_complete=lambda result: chat_service.complete(session, result),
        )
    except AppError:
        await chat_service.abort(session)
        raise
    except Exception as exc:
        logger.exception("chat dispatch failed")
        await chat_service.abort(session, error_message=str(exc)[:500])
        raise RunStartFailed() from exc
    # 请求体不合法 / 会话不存在时适配器直接返回普通 Response，此时也要释放锁并结束 run
    if not isinstance(response, StreamingResponse):
        await chat_service.abort(session, error_message="non_streaming_response")
        return response
    response.body_iterator = chat_service.wrap_stream(session, response.body_iterator)
    return response
