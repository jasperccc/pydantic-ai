import logging
from contextlib import asynccontextmanager

import asyncpg
from fastapi import FastAPI
from pydantic_ai_harness.conversation_store import PostgresConversationStore
from pydantic_ai_harness.spend_limits import PostgresSpendStore

from app.api.routers import chat, conversations, files, health
from app.application.run_service import RunService
from app.core.config import settings
from app.core.errors import register_exception_handlers
from app.core.observability import configure_observability
from app.infra.agents.registry import AgentRegistry
from app.infra.db.engine import SessionLocal, engine
from app.infra.db.uow import SqlAlchemyUnitOfWork
from app.infra.harness.store import HarnessConversationHistory
from app.infra.locks import ConversationLocks
from app.infra.storage.local import LocalStorage

logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.workspace_root.mkdir(parents=True, exist_ok=True)
    pool = await asyncpg.create_pool(settings.database_dsn, min_size=1, max_size=10)
    conversation_store = PostgresConversationStore(pool=pool)
    spend_store = PostgresSpendStore(pool)
    storage = LocalStorage(settings.workspace_root)

    app.state.pg_pool = pool
    app.state.conversation_store = conversation_store
    app.state.spend_store = spend_store
    app.state.storage = storage
    app.state.history = HarnessConversationHistory(conversation_store)
    app.state.locks = ConversationLocks()
    app.state.agents = AgentRegistry(storage, spend_store)
    app.state.run_service = RunService(
        lambda: SqlAlchemyUnitOfWork(SessionLocal), storage
    )

    configure_observability(app)
    yield
    await pool.close()
    await engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(title="通用任务工作台", version="0.1.0", lifespan=lifespan)
    for router in (health.router, conversations.router, chat.router, files.router):
        app.include_router(router, prefix="/api")
    register_exception_handlers(app)
    return app


app = create_app()
