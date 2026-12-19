"""提示词版本管理与按用户灰度。

新增提示词版本时在 PROMPT_VERSIONS 里加一项（例如 "v2"），把 PROMPT_VERSION 指过去即可全量，
或设置 PROMPT_CANARY_VERSION=v2 + PROMPT_CANARY_PERCENT=10 按用户哈希灰度；每次 run 会记录
实际使用的版本到 runs.prompt_version，评测/用量看板可以按版本对比。
"""

from __future__ import annotations

import hashlib

from app.agents.instructions import SYSTEM_INSTRUCTIONS
from app.core.config import settings

PROMPT_VERSIONS: dict[str, str] = {
    "v1": SYSTEM_INSTRUCTIONS,
}


def _bucket(user_id: str, version: str) -> int:
    digest = hashlib.sha256(f"{user_id}:{version}".encode()).hexdigest()
    return int(digest[:8], 16) % 100


def resolve_prompt(user_id: str | None = None) -> tuple[str, str]:
    """返回 (版本号, 系统提示词)；同一用户对同一灰度版本结果稳定。"""
    base = (
        settings.prompt_version if settings.prompt_version in PROMPT_VERSIONS else "v1"
    )
    canary = settings.prompt_canary_version.strip()
    percent = max(0, min(100, settings.prompt_canary_percent))
    if (
        canary
        and canary in PROMPT_VERSIONS
        and canary != base
        and percent > 0
        and user_id is not None
        and _bucket(str(user_id), canary) < percent
    ):
        return canary, PROMPT_VERSIONS[canary]
    return base, PROMPT_VERSIONS[base]
