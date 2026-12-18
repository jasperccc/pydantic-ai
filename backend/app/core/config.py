from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    default_model: str = "deepseek:deepseek-v4-pro"

    database_url: str = "postgresql+asyncpg://app:app@localhost:55432/workbench"
    workspace_root: Path = PROJECT_ROOT / "data" / "workspaces"

    request_limit: int = 200
    daily_budget_usd: float = 2.0
    # 剩余预算低于这个数就不开新 run（不够跑一轮，开了也会立刻撞上限）
    min_run_budget_usd: float = 0.01
    # 每日预算收尾预留：还剩这么多时就让模型总结收尾，留给最后一次答复
    budget_reserve_usd: float = 0.01
    max_upload_mb: int = 20
    max_files_per_conversation: int = 10
    max_total_upload_mb: int = 200

    log_level: str = "INFO"

    # 沙箱：每会话一个 Docker 容器（pydantic-ai-harness 的 DockerContainer）
    sandbox_image: str = "workbench-sandbox:local"
    # compose 里工作区命名卷名（容器内看不到宿主机路径，用卷子路径挂载）；留空则 bind mount workspace_root（本机直接跑 backend 时用）
    sandbox_workspace_volume: str = ""
    sandbox_allow_internet: bool = False
    sandbox_memory: str = "2g"
    sandbox_cpus: str = "1"
    sandbox_pids_limit: int = 512
    sandbox_idle_minutes: int = 30
    sandbox_reap_interval_seconds: int = 300

    # 登录会话 Cookie：阶段 2 上 HTTPS 后把 COOKIE_SECURE 设为 true
    session_cookie_name: str = "wb_session"
    session_ttl_days: int = 30
    cookie_secure: bool = False

    @property
    def database_dsn(self) -> str:
        """asyncpg 原生 DSN（给 Harness 的 Postgres 存储用）。"""
        return self.database_url.replace("postgresql+asyncpg://", "postgresql://", 1)


settings = Settings()
