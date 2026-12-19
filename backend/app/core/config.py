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
    # 可选模型（逗号分隔，provider:model）；DEFAULT_MODEL 会自动包含在列表首位
    available_models: str = "deepseek:deepseek-v4-pro,deepseek:deepseek-flash"

    database_url: str = "postgresql+asyncpg://app:app@localhost:55432/workbench"
    workspace_root: Path = PROJECT_ROOT / "data" / "workspaces"

    request_limit: int = 200
    daily_budget_usd: float = 2.0
    platform_daily_alert_usd: float = 0.0
    # 剩余预算低于这个数就不开新 run（不够跑一轮，开了也会立刻撞上限）
    min_run_budget_usd: float = 0.01
    # 每日预算收尾预留：还剩这么多时就让模型总结收尾，留给最后一次答复
    budget_reserve_usd: float = 0.01
    max_upload_mb: int = 20
    max_files_per_conversation: int = 10
    max_total_upload_mb: int = 200
    # 每用户同时运行的会话上限（进程内计数）；超出后进入 FIFO 队列，队列也满返回 429 concurrency_limit
    max_concurrent_runs_per_user: int = 3
    max_queue_per_user: int = 5
    # 模型调用失败（超时/限流）重试次数与回退模型（provider:model，留空不启用）
    model_retries: int = 2
    fallback_model: str = "deepseek:deepseek-flash"
    # 提示词版本管理与灰度：PROMPT_VERSION 是默认版本，PROMPT_CANARY_VERSION 按用户哈希灰度 PROMPT_CANARY_PERCENT%
    prompt_version: str = "v1"
    prompt_canary_version: str = ""
    prompt_canary_percent: int = 0
    # 管理员邮箱（逗号分隔）：这些邮箱登录后自动拥有管理员权限，可看平台总览
    admin_emails: str = ""

    log_level: str = "INFO"

    # 审批：10 分钟无人响应自动拒绝；后台定时扫描超时审批的间隔
    approval_timeout_minutes: int = 10
    approval_reap_interval_seconds: int = 30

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

    # 产物短时效下载链接：HMAC 签名密钥（留空时启动随机生成，重启后旧链接失效）与有效秒数
    download_url_secret: str = ""
    download_url_ttl_seconds: int = 300

    @property
    def database_dsn(self) -> str:
        """asyncpg 原生 DSN（给 Harness 的 Postgres 存储用）。"""
        return self.database_url.replace("postgresql+asyncpg://", "postgresql://", 1)

    @property
    def admin_email_set(self) -> set[str]:
        return {e.strip().lower() for e in self.admin_emails.split(",") if e.strip()}

    @property
    def model_options(self) -> list[str]:
        names = [m.strip() for m in self.available_models.split(",") if m.strip()]
        if self.default_model and self.default_model not in names:
            names.insert(0, self.default_model)
        return names


settings = Settings()
