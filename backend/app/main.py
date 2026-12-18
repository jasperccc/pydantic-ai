import asyncio
import logging
import secrets
import uuid
from contextlib import asynccontextmanager, suppress
from decimal import Decimal

import asyncpg
from fastapi import FastAPI
from pydantic_ai_harness.conversation_store import PostgresConversationStore
from pydantic_ai_harness.permissions import RememberedApproval
from pydantic_ai_harness.spend_limits import PostgresSpendStore

from app.agents.factory import build_spend_limits
from app.agents.registry import AgentRegistry
from app.api.api import api_router
from app.core.config import settings
from app.core.exception_handlers import register_exception_handlers
from app.core.observability import configure_observability
from app.db.session import SessionLocal, engine
from app.harness.budget import DailyBudget
from app.harness.store import HarnessConversationHistory
from app.locks import ConversationLocks, UserRunLimiter
from app.repositories.approval_repository import ApprovalRepository
from app.sandbox.docker import DockerSandbox
from app.services.approval_reaper import ApprovalReaper
from app.services.run_service import RunService
from app.services.sandbox_reaper import SandboxReaper
from app.storage.local import LocalStorage

logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))
logger = logging.getLogger(__name__)


async def load_remembered_permissions(
    conversation_id: str,
) -> set[RememberedApproval]:
    """从库里加载该会话“总是允许”的权限，给 Agent 的 Permissions 用。"""
    try:
        cid = uuid.UUID(conversation_id)
    except ValueError:
        return set()
    async with SessionLocal() as db:
        rows = await ApprovalRepository(db).list_remembered(cid)
        return {
            RememberedApproval(conversation_id, row.tool_name, row.subject)
            for row in rows
        }


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.workspace_root.mkdir(parents=True, exist_ok=True)
    pool = await asyncpg.create_pool(settings.database_dsn, min_size=1, max_size=10)
    conversation_store = PostgresConversationStore(pool=pool)
    spend_store = PostgresSpendStore(pool)
    spend_limits = build_spend_limits(spend_store)
    storage = LocalStorage(settings.workspace_root)
    download_secret = settings.download_url_secret
    if not download_secret:
        download_secret = secrets.token_urlsafe(32)
        logger.warning(
            "DOWNLOAD_URL_SECRET 未设置，已生成进程内临时密钥；重启后旧下载链接会失效"
        )
    budget = DailyBudget(spend_limits, Decimal(str(settings.daily_budget_usd)))
    sandbox = DockerSandbox.from_settings()
    locks = ConversationLocks()
    user_limiter = UserRunLimiter(settings.max_concurrent_runs_per_user)
    try:
        if not await sandbox.image_exists():
            logger.warning(
                "沙箱镜像 %s 不存在：先执行 docker build -t %s ./sandbox",
                sandbox.image,
                sandbox.image,
            )
    except Exception:
        logger.warning("检查沙箱镜像失败（docker CLI 是否可用？）", exc_info=True)

    history = HarnessConversationHistory(conversation_store)
    agents = AgentRegistry(
        storage,
        budget,
        sandbox,
        load_remembered=load_remembered_permissions,
    )
    run_service = RunService(SessionLocal, storage, settings.approval_timeout_minutes)

    app.state.pg_pool = pool
    app.state.conversation_store = conversation_store
    app.state.spend_store = spend_store
    app.state.spend_limits = spend_limits
    app.state.budget = budget
    app.state.storage = storage
    app.state.download_secret = download_secret
    app.state.sandbox = sandbox
    app.state.history = history
    app.state.locks = locks
    app.state.user_limiter = user_limiter
    app.state.agents = agents
    app.state.run_service = run_service

    sandbox_reaper = SandboxReaper(
        session_factory=SessionLocal,
        sandbox=sandbox,
        locks=locks,
        idle_minutes=settings.sandbox_idle_minutes,
        interval_seconds=settings.sandbox_reap_interval_seconds,
    )
    approval_reaper = ApprovalReaper(
        session_factory=SessionLocal,
        locks=locks,
        user_limiter=user_limiter,
        agents=agents,
        history=history,
        runs=run_service,
        sandbox=sandbox,
        budget=budget,
        request_limit=settings.request_limit,
        min_run_budget_usd=settings.min_run_budget_usd,
        interval_seconds=settings.approval_reap_interval_seconds,
    )
    tasks = [
        asyncio.create_task(sandbox_reaper.run()),
        asyncio.create_task(approval_reaper.run()),
    ]

    configure_observability(app)
    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        for task in tasks:
            with suppress(asyncio.CancelledError):
                await task
        await pool.close()
        await engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(title="通用任务工作台", version="0.1.0", lifespan=lifespan)
    app.include_router(api_router, prefix="/api")
    register_exception_handlers(app)
    return app


app = create_app()
