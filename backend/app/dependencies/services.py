"""依赖组装：把 db 和外部能力（storage / agents / locks / history）注入到各 service。"""

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.registry import AgentRegistry
from app.core.config import settings
from app.dependencies.database import get_db
from app.harness.budget import DailyBudget
from app.harness.store import HarnessConversationHistory
from app.locks import ConversationLocks, UserRunLimiter
from app.repositories.approval_repository import ApprovalRepository
from app.repositories.audit_repository import AuditRepository
from app.repositories.auth_session_repository import AuthSessionRepository
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.file_repository import FileRepository
from app.repositories.run_repository import RunRepository
from app.repositories.user_repository import UserRepository
from app.sandbox.docker import DockerSandbox
from app.services.approval_service import ApprovalService
from app.services.audit_service import AuditService
from app.services.auth_service import AuthService
from app.services.chat_service import ChatService
from app.services.conversation_service import ConversationService
from app.services.file_service import FileService
from app.services.run_service import RunService
from app.storage.local import LocalStorage


def get_storage(request: Request) -> LocalStorage:
    return request.app.state.storage


def get_download_secret(request: Request) -> str:
    return request.app.state.download_secret


def get_history(request: Request) -> HarnessConversationHistory:
    return request.app.state.history


def get_locks(request: Request) -> ConversationLocks:
    return request.app.state.locks


def get_user_limiter(request: Request) -> UserRunLimiter:
    return request.app.state.user_limiter


def get_agents(request: Request) -> AgentRegistry:
    return request.app.state.agents


def get_run_service(request: Request) -> RunService:
    return request.app.state.run_service


def get_budget(request: Request) -> DailyBudget:
    return request.app.state.budget


def get_sandbox(request: Request) -> DockerSandbox:
    return request.app.state.sandbox


def get_auth_service(db: AsyncSession = Depends(get_db)) -> AuthService:
    return AuthService(
        db,
        users=UserRepository(db),
        sessions=AuthSessionRepository(db),
        session_ttl_days=settings.session_ttl_days,
    )


def get_audit_service(db: AsyncSession = Depends(get_db)) -> AuditService:
    return AuditService(db, audit=AuditRepository(db))


def get_approval_service(db: AsyncSession = Depends(get_db)) -> ApprovalService:
    return ApprovalService(
        db,
        approvals=ApprovalRepository(db),
        conversations=ConversationRepository(db),
        timeout_minutes=settings.approval_timeout_minutes,
    )


def get_conversation_service(
    db: AsyncSession = Depends(get_db),
    storage: LocalStorage = Depends(get_storage),
    history: HarnessConversationHistory = Depends(get_history),
    agents: AgentRegistry = Depends(get_agents),
    locks: ConversationLocks = Depends(get_locks),
    sandbox: DockerSandbox = Depends(get_sandbox),
) -> ConversationService:
    return ConversationService(
        db,
        conversations=ConversationRepository(db),
        runs=RunRepository(db),
        storage=storage,
        history=history,
        agents=agents,
        locks=locks,
        sandbox=sandbox,
    )


def get_file_service(
    db: AsyncSession = Depends(get_db),
    storage: LocalStorage = Depends(get_storage),
    download_secret: str = Depends(get_download_secret),
) -> FileService:
    return FileService(
        db,
        conversations=ConversationRepository(db),
        files=FileRepository(db),
        storage=storage,
        download_secret=download_secret,
        download_ttl_seconds=settings.download_url_ttl_seconds,
    )


def get_chat_service(
    db: AsyncSession = Depends(get_db),
    locks: ConversationLocks = Depends(get_locks),
    user_limiter: UserRunLimiter = Depends(get_user_limiter),
    agents: AgentRegistry = Depends(get_agents),
    history: HarnessConversationHistory = Depends(get_history),
    runs: RunService = Depends(get_run_service),
    budget: DailyBudget = Depends(get_budget),
    sandbox: DockerSandbox = Depends(get_sandbox),
) -> ChatService:
    return ChatService(
        conversations=ConversationRepository(db),
        locks=locks,
        user_limiter=user_limiter,
        agents=agents,
        history=history,
        runs=runs,
        budget=budget,
        sandbox=sandbox,
        approvals=ApprovalService(
            db,
            approvals=ApprovalRepository(db),
            conversations=ConversationRepository(db),
            timeout_minutes=settings.approval_timeout_minutes,
        ),
        request_limit=settings.request_limit,
        min_run_budget_usd=settings.min_run_budget_usd,
    )
