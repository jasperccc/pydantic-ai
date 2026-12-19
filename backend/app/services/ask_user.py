"""AskUser 的进程内问答中转：Agent 调用 ask_user_question 时在这里等待，
前端从 run_state 拿到待回答问题，POST 答案后唤醒工具继续执行。"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from pydantic_ai_harness.ask_user import AskUserRequest, AskUserResponse


@dataclass
class PendingQuestion:
    key: str
    request: AskUserRequest
    future: asyncio.Future[AskUserResponse]


def _key(ctx: Any, request: AskUserRequest) -> str:
    conversation_id = getattr(ctx, "conversation_id", None)
    if conversation_id:
        return str(conversation_id)
    deps = getattr(ctx, "deps", None)
    dep_cid = getattr(deps, "conversation_id", None)
    if dep_cid:
        return str(dep_cid)
    return request.id


def serialize_request(request: AskUserRequest) -> dict[str, Any]:
    return {
        "request_id": request.id,
        "questions": [
            {
                "header": q.header,
                "question": q.question,
                "multi_select": bool(q.multi_select),
                "options": [
                    {"label": option.label, "description": option.description}
                    for option in q.options
                ],
            }
            for q in request.questions
        ],
    }


class AskUserBroker:
    """每个会话同时最多一个待回答的问题（一个会话同时只跑一个 run）。"""

    def __init__(self) -> None:
        self._pending: dict[str, PendingQuestion] = {}

    async def ask(self, ctx: Any, request: AskUserRequest) -> AskUserResponse:
        key = _key(ctx, request)
        loop = asyncio.get_running_loop()
        future: asyncio.Future[AskUserResponse] = loop.create_future()
        entry = PendingQuestion(key=key, request=request, future=future)
        self._pending[key] = entry
        try:
            return await future
        finally:
            if self._pending.get(key) is entry:
                self._pending.pop(key, None)

    def pending_for(self, conversation_id: str) -> AskUserRequest | None:
        entry = self._pending.get(conversation_id)
        if entry is None or entry.future.done():
            return None
        return entry.request

    def answer(
        self,
        conversation_id: str,
        request_id: str | None,
        response: AskUserResponse,
    ) -> bool:
        entry = self._pending.get(conversation_id)
        if entry is None or entry.future.done():
            return False
        if request_id and entry.request.id != request_id:
            return False
        entry.future.set_result(response)
        return True

    def cancel(self, conversation_id: str) -> None:
        """run 被取消/删除时让等待中的工具返回“用户取消”，避免协程悬空。"""
        entry = self._pending.get(conversation_id)
        if entry is None:
            return
        if not entry.future.done():
            entry.future.set_result(AskUserResponse(cancelled=True))
