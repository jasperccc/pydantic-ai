import logging
from contextlib import asynccontextmanager

import asyncpg
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic_ai_harness.conversation_store import PostgresConversationStore
from pydantic_ai_harness.spend_limits import PostgresSpendStore

from app.api import chat, conversations, files, health
from app.config import settings
from app.db import engine

logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.workspace_root.mkdir(parents=True, exist_ok=True)
    pool = await asyncpg.create_pool(settings.database_dsn, min_size=1, max_size=10)
    app.state.pg_pool = pool
    app.state.conversation_store = PostgresConversationStore(pool=pool)
    app.state.spend_store = PostgresSpendStore(pool)
    try:
        import logfire

        logfire.configure(service_name="workbench", send_to_logfire="if-token-present")
        logfire.instrument_pydantic_ai()
        try:
            logfire.instrument_fastapi(app)
        except Exception:
            logger.warning("logfire fastapi instrumentation failed", exc_info=True)
    except Exception:
        logger.warning("logfire setup skipped", exc_info=True)
    yield
    await pool.close()
    await engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(title="通用任务工作台", version="0.1.0", lifespan=lifespan)
    for r in (health.router, conversations.router, chat.router, files.router):
        app.include_router(r, prefix="/api")

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        detail = exc.detail
        if isinstance(detail, dict):
            body = {"code": detail.get("code", "error"), "message": detail.get("message", str(detail))}
        else:
            body = {"code": f"http_{exc.status_code}", "message": str(detail)}
        return JSONResponse(status_code=exc.status_code, content=body)

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        return JSONResponse(status_code=422, content={"code": "validation_error", "message": "请求参数不合法"})

    return app


app = create_app()
