import asyncio
import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic_ai import UsageLimits
from pydantic_ai.ui.vercel_ai import VercelAIAdapter
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user
from app.config import settings
from app.db import get_session
from app.models import User
from app.services import agent_service, conversation_service, run_service, workspace_service

logger = logging.getLogger(__name__)
router = APIRouter(tags=["chat"])

_locks: dict[str, asyncio.Lock] = {}


@router.post("/conversations/{conversation_id}/chat")
async def chat(
    conversation_id: uuid.UUID,
    request: Request,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    conv = await conversation_service.get_conversation(session, conversation_id, user.id)
    if conv is None:
        raise HTTPException(status_code=404, detail={"code": "conversation_not_found", "message": "会话不存在"})

    cid = str(conversation_id)
    lock = _locks.setdefault(cid, asyncio.Lock())
    if lock.locked():
        raise HTTPException(status_code=409, detail={"code": "conversation_busy", "message": "这个会话正在运行中，请稍候"})
    await lock.acquire()

    run_id: uuid.UUID | None = None
    try:
        await run_service.mark_stale_runs(session, conversation_id)
        run_id = await run_service.create_run(session, conversation_id, user.id, conv.model)
        workspace = workspace_service.ensure_workspace(cid)
        agent = agent_service.get_agent(cid, workspace, request.app.state.spend_store)

        async def on_complete(result) -> None:
            await run_service.complete_run(run_id, conversation_id, result)

        response = await VercelAIAdapter.dispatch_request(
            request,
            agent=agent,
            sdk_version=6,
            conversation_store=request.app.state.conversation_store,
            conversation_scope=str(user.id),
            conversation_id=cid,
            usage_limits=UsageLimits(request_limit=settings.request_limit),
            on_complete=on_complete,
        )
    except HTTPException:
        if run_id is not None:
            await run_service.fail_run(run_id, "request_error")
        lock.release()
        raise
    except Exception as exc:
        logger.exception("chat dispatch failed")
        if run_id is not None:
            await run_service.fail_run(run_id, "request_error", str(exc)[:500])
        lock.release()
        raise HTTPException(status_code=500, detail={"code": "run_start_failed", "message": "启动运行失败，请重试"}) from exc

    original_iterator = response.body_iterator

    async def wrapped_iterator():
        completed_normally = False
        try:
            async for chunk in original_iterator:
                yield chunk
            completed_normally = True
        except asyncio.CancelledError:
            await run_service.cancel_run(run_id)
            raise
        except GeneratorExit:
            try:
                await run_service.cancel_run(run_id)
            except Exception:
                pass
            raise
        except Exception:
            logger.exception("chat stream failed")
            await run_service.fail_run(run_id, "stream_error")
            raise
        finally:
            if completed_normally:
                # on_complete 已在流结束前执行；若 run 仍是 running 说明流异常结束，按失败处理
                await run_service.fail_run(run_id, "stream_ended")
            lock.release()

    response.body_iterator = wrapped_iterator()
    return response
