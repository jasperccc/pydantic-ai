"""依赖组装：把 infra 实现注入到 application 用例里，是唯一允许同时 import api / application / infra 的地方。"""

import uuid
from collections.abc import AsyncIterator

from fastapi import Depends, Request

from app.application.chat_service import ChatService
from app.application.conversation_service import ConversationService
from app.application.file_service import FileService
from app.application.ports import (
    AgentFactory,
    ConversationHistory,
    Locks,
    Storage,
    UnitOfWork,
)
from app.application.run_service import RunService
from app.core.config import settings
from app.domain.errors import LocalUserMissing
from app.infra.db.engine import SessionLocal
from app.infra.db.models import User
from app.infra.db.uow import SqlAlchemyUnitOfWork


async def get_uow() -> AsyncIterator[UnitOfWork]:
    async with SqlAlchemyUnitOfWork(SessionLocal) as uow:
        yield uow


async def current_user(uow: UnitOfWork = Depends(get_uow)) -> User:
    """阶段 1 固定本地用户；阶段 2 换成登录校验。"""
    user = await uow.users.get(uuid.UUID(settings.local_user_id))
    if user is None:
        raise LocalUserMissing()
    return user


def get_storage(request: Request) -> Storage:
    return request.app.state.storage


def get_history(request: Request) -> ConversationHistory:
    return request.app.state.history


def get_locks(request: Request) -> Locks:
    return request.app.state.locks


def get_agents(request: Request) -> AgentFactory:
    return request.app.state.agents


def get_run_service(request: Request) -> RunService:
    return request.app.state.run_service


def get_conversation_service(
    uow: UnitOfWork = Depends(get_uow),
    storage: Storage = Depends(get_storage),
    history: ConversationHistory = Depends(get_history),
    agents: AgentFactory = Depends(get_agents),
    locks: Locks = Depends(get_locks),
) -> ConversationService:
    return ConversationService(
        uow, storage=storage, history=history, agents=agents, locks=locks
    )


def get_file_service(
    uow: UnitOfWork = Depends(get_uow),
    storage: Storage = Depends(get_storage),
) -> FileService:
    return FileService(uow, storage=storage)


def get_chat_service(
    uow: UnitOfWork = Depends(get_uow),
    locks: Locks = Depends(get_locks),
    agents: AgentFactory = Depends(get_agents),
    history: ConversationHistory = Depends(get_history),
    runs: RunService = Depends(get_run_service),
) -> ChatService:
    return ChatService(
        uow,
        locks=locks,
        agents=agents,
        history=history,
        runs=runs,
        request_limit=settings.request_limit,
    )
