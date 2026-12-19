import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class EvalRun(Base):
    """一次评测回归的结果快照：用于比较不同模型/提示词版本的得分、成本与耗时。"""

    __tablename__ = "eval_runs"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, server_default=text("gen_random_uuid()")
    )
    label: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str | None] = mapped_column(Text, nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(Text, nullable=True)
    cases: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    passed: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    score: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0, server_default="0"
    )
    avg_cost_usd: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0, server_default="0"
    )
    avg_duration_ms: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0, server_default="0"
    )
    details: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
