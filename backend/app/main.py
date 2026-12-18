import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from decimal import Decimal

import asyncpg
from fastapi import FastAPI
from pydantic_ai_harness.conversation_store import PostgresConversationStore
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
from app.locks import ConversationLocks
from app.sandbox.docker import DockerSandbox
from app.services.run_service import RunService
from app.services.sandbox_reaper import SandboxReaper
from app.storage.local import LocalStorage

logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.workspace_root.mkdir(parents=True, exist_ok=True)
    pool = await asyncpg.create_pool(settings.database_dsn, min_size=1, max_size=10)
    conversation_store = PostgresConversationStore(pool=pool)
    spend_store = PostgresSpendStore(pool)
    spend_limits = build_spend_limits(spend_store)
    storage = LocalStorage(settings.workspace_root)
    budget = DailyBudget(spend_limits, Decimal(str(settings.daily_budget_usd)))
    sandbox = DockerSandbox.from_settings()
    locks = ConversationLocks()
    try:
        if not await sandbox.image_exists():
            logger.warning(
                "沙箱镜像 %s 不存在：先执行 docker build -t %s ./sandbox",
                sandbox.image,
                sandbox.image,
            )
    except Exception:
        logger.warning("检查沙箱镜像失败（docker CLI 是否可用？）", exc_info=True)

    app.state.pg_pool = pool
    app.state.conversation_store = conversation_store
    app.state.spend_store = spend_store
    app.state.spend_limits = spend_limits
    app.state.budget = budget
    app.state.storage = storage
    app.state.sandbox = sandbox
    app.state.history = HarnessConversationHistory(conversation_store)
    app.state.locks = locks
    app.state.agents = AgentRegistry(storage, budget, sandbox)
    app.state.run_service = RunService(SessionLocal, storage)
    reaper = SandboxReaper(
        session_factory=SessionLocal,
        sandbox=sandbox,
        locks=locks,
        idle_minutes=settings.sandbox_idle_minutes,
        interval_seconds=settings.sandbox_reap_interval_seconds,
    )
    reaper_task = asyncio.create_task(reaper.run())

    configure_observability(app)
    try:
        yield
    finally:
        reaper_task.cancel()
        with suppress(asyncio.CancelledError):
            await reaper_task
        await pool.close()
        await engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(title="通用任务工作台", version="0.1.0", lifespan=lifespan)
    app.include_router(api_router, prefix="/api")
    register_exception_handlers(app)
    return app


app = create_app()
