import logging
import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import ValidationError
from pydantic_ai.ui.vercel_ai import VercelAIAdapter
from pydantic_ai.ui.vercel_ai.request_types import ToolApprovalResponded
from starlette.responses import StreamingResponse

from app.core.exceptions import AppError, RunStartFailed
from app.dependencies.auth import current_user
from app.dependencies.services import get_chat_service
from app.models import User
from app.schemas.run import (
    AnswerIn,
    AnswerOut,
    CancelOut,
    ResumeIn,
    ResumeOut,
    RunStateOut,
)
from app.services.approval_service import ApprovalAnswer
from app.services.chat_service import ChatService

logger = logging.getLogger(__name__)
router = APIRouter(tags=["chat"])

SSE_HEADERS = {
    "Cache-Control": "no-cache, no-transform",
    "X-Accel-Buffering": "no",
    "x-vercel-ai-ui-message-stream": "v1",
}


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


def sse_response(stream: AsyncIterator[bytes], run_id: str) -> StreamingResponse:
    return StreamingResponse(
        stream,
        media_type="text/event-stream",
        headers={**SSE_HEADERS, "X-Run-Id": run_id},
    )


@router.post("/conversations/{conversation_id}/chat")
async def chat(
    conversation_id: uuid.UUID,
    request: Request,
    user: User = Depends(current_user),
    chat_service: ChatService = Depends(get_chat_service),
):
    """发起一轮对话：run 在后台执行，这个响应只是订阅它的 SSE 事件流。

    客户端断开只会退订，不会中断 run；重新打开页面可再订阅 /stream 继续看进度。
    """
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
        run_id = await chat_service.launch(session, raw_body, answers)
    except AppError:
        await chat_service.abort(session)
        raise
    except Exception as exc:
        logger.exception("chat launch failed")
        await chat_service.abort(session, error_message=str(exc)[:500])
        raise RunStartFailed() from exc
    return sse_response(chat_service.hub.subscribe(run_id), run_id)


@router.get("/conversations/{conversation_id}/run", response_model=RunStateOut)
async def get_run_state(
    conversation_id: uuid.UUID,
    user: User = Depends(current_user),
    chat_service: ChatService = Depends(get_chat_service),
):
    """当前会话的运行状态：在跑/排队（含位次）/上次运行结果。前端轮询这个恢复长任务界面。"""
    state = await chat_service.run_state(conversation_id, user.id)
    return RunStateOut(**state)


@router.get("/conversations/{conversation_id}/stream")
async def stream_active_run(
    conversation_id: uuid.UUID,
    after: int = Query(default=0, ge=0),
    user: User = Depends(current_user),
    chat_service: ChatService = Depends(get_chat_service),
):
    """重连到当前正在跑的 run：从第 after 个分片开始重放并续订；没有在跑返回 204。"""
    stream = await chat_service.subscribe_active(conversation_id, user.id, after)
    if stream is None:
        return Response(status_code=204)
    run = chat_service.hub.active_for_conversation(str(conversation_id))
    run_id = run.run_id if run is not None else ""
    return sse_response(stream, run_id)


@router.post(
    "/conversations/{conversation_id}/cancel", response_model=CancelOut, status_code=202
)
async def cancel_active_run(
    conversation_id: uuid.UUID,
    user: User = Depends(current_user),
    chat_service: ChatService = Depends(get_chat_service),
):
    """取消当前会话正在跑或排队中的 run；已完成的部分消息会保留。"""
    cancelled = await chat_service.cancel_active(conversation_id, user.id)
    return CancelOut(cancelled=cancelled)


@router.post(
    "/conversations/{conversation_id}/resume", response_model=ResumeOut, status_code=202
)
async def resume_run(
    conversation_id: uuid.UUID,
    body: ResumeIn | None = None,
    user: User = Depends(current_user),
    chat_service: ChatService = Depends(get_chat_service),
):
    """从检查点继续执行：后台起一个新 run，前端像普通后台任务一样订阅 /stream 即可。"""
    run_id = await chat_service.resume(
        conversation_id,
        user.id,
        run_id=body.run_id if body else None,
        prompt=body.prompt if body else None,
    )
    return ResumeOut(run_id=run_id)


@router.post("/conversations/{conversation_id}/answer", response_model=AnswerOut)
async def answer_question(
    conversation_id: uuid.UUID,
    body: AnswerIn,
    user: User = Depends(current_user),
    chat_service: ChatService = Depends(get_chat_service),
):
    """回答 AskUser 选择题：唤醒等待中的 run 继续执行。"""
    answered = await chat_service.answer_question(
        conversation_id,
        user.id,
        request_id=body.request_id,
        answers=[item.model_dump() for item in body.answers],
        cancelled=body.cancelled,
    )
    return AnswerOut(answered=answered)
