import logging

from fastapi import FastAPI

logger = logging.getLogger(__name__)


def configure_observability(app: FastAPI) -> None:
    """初始化 Logfire / OpenTelemetry；没有 token 或初始化失败时不阻塞服务启动。"""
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
