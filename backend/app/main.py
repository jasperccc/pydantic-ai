import logging
from contextlib import asynccontextmanager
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
from app.services.run_service import RunService
from app.storage.local import LocalStorage

logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.workspace_root.mkdir(parents=True, exist_ok=True)
    pool = await asyncpg.create_pool(settings.database_dsn, min_size=1, max_size=10)
    conversation_store = PostgresConversationStore(pool=pool)
    spend_store = PostgresSpendStore(pool)
    spend_limits = build_spend_limits(spend_store)
    storage = LocalStorage(settings.workspace_root)
    budget = DailyBudget(spend_limits, Decimal(str(settings.daily_budget_usd)))

    app.state.pg_pool = pool
    app.state.conversation_store = conversation_store
    app.state.spend_store = spend_store
    app.state.spend_limits = spend_limits
    app.state.budget = budget
    app.state.storage = storage
    app.state.history = HarnessConversationHistory(conversation_store)
    app.state.locks = ConversationLocks()
    app.state.agents = AgentRegistry(storage, budget)
    app.state.run_service = RunService(SessionLocal, storage)

    configure_observability(app)
    yield
    await pool.close()
    await engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(title="通用任务工作台", version="0.1.0", lifespan=lifespan)
    app.include_router(api_router, prefix="/api")
    register_exception_handlers(app)
    return app


app = create_app()
