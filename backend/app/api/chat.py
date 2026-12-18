import logging
import uuid

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from pydantic import ValidationError
from pydantic_ai import UsageLimits
from pydantic_ai.ui.vercel_ai import VercelAIAdapter
from pydantic_ai.ui.vercel_ai.request_types import ToolApprovalResponded
from starlette.responses import StreamingResponse

from app.core.exceptions import AppError, RunStartFailed
from app.dependencies.auth import current_user
from app.dependencies.services import get_chat_service
from app.models import User
from app.services.approval_service import ApprovalAnswer
from app.services.chat_service import ChatService

logger = logging.getLogger(__name__)
router = APIRouter(tags=["chat"])


def parse_approval_answers(raw_body: bytes) -> list[ApprovalAnswer]:
    """从 Vercel AI 请求体里提取前端提交的审批答复（已带输出的调用不再重复处理）。"""
    run_input = VercelAIAdapter.build_run_input(raw_body)
    answers: list[ApprovalAnswer] = []
    seen: set[str] = set()
    for message in getattr(run_input, "messages", []) or []:
        if getattr(message, "role", None) != "assistant":
            continue
        parts = getattr(message, "parts", []) or []
        finished = {
            getattr(part, "tool_call_id", None)
            for part in parts
            if getattr(part, "state", None)
            in {"output-available", "output-denied", "output-error"}
        }
        for part in parts:
            if getattr(part, "state", None) != "approval-responded":
                continue
            call_id = getattr(part, "tool_call_id", None)
            approval = getattr(part, "approval", None)
            if (
                not call_id
                or call_id in finished
                or call_id in seen
                or not isinstance(approval, ToolApprovalResponded)
            ):
                continue
            seen.add(call_id)
            answers.append(
                ApprovalAnswer(
                    tool_call_id=call_id,
                    approved=bool(approval.approved),
                    reason=approval.reason,
                )
            )
    return answers


@router.post("/conversations/{conversation_id}/chat")
async def chat(
    conversation_id: uuid.UUID,
    request: Request,
    user: User = Depends(current_user),
    chat_service: ChatService = Depends(get_chat_service),
):
    raw_body = await request.body()
    try:
        answers = parse_approval_answers(raw_body)
    except ValidationError as exc:
        try:
            content = exc.json()
        except ValueError:
            content = exc.json(include_input=False)
        return Response(content=content, media_type="application/json", status_code=422)

    session = await chat_service.begin(conversation_id, user.id)
    try:
        deferred = await chat_service.prepare_approvals(session, answers)
        response = await VercelAIAdapter.dispatch_request(
            request,
            agent=session.agent,
            deps=session.deps,
            sdk_version=6,
            conversation_store=session.conversation_store,
            conversation_scope=str(user.id),
            conversation_id=str(conversation_id),
            workspace=session.workspace,  # 旧容器 ref 就挂回去，否则 'new' 由 DockerContainer 新建
            deferred_tool_results=deferred,  # 带审批人/“总是允许”元数据的审批答复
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
