from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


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
    max_upload_mb: int = 20
    max_files_per_conversation: int = 10
    max_total_upload_mb: int = 200

    log_level: str = "INFO"
    local_user_id: str = "00000000-0000-0000-0000-000000000001"

    @property
    def database_dsn(self) -> str:
        """asyncpg 原生 DSN（给 Harness 的 Postgres 存储用）。"""
        return self.database_url.replace("postgresql+asyncpg://", "postgresql://", 1)


settings = Settings()
