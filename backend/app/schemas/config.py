from pydantic import BaseModel


class AppConfigOut(BaseModel):
    default_model: str
    models: list[str]
    max_upload_mb: int
    max_files_per_conversation: int
    max_total_upload_mb: int
    allowed_extensions: list[str]
    daily_budget_usd: float
