"""数据库里的 workspace_ref 文本与 harness `WorkspaceRef` 的互转。"""

from __future__ import annotations

from typing import Any

from pydantic_ai.messages import WorkspaceRef

PROVIDER = "docker"


def format_ref(ref: WorkspaceRef) -> str:
    """存库格式：`docker:<容器名>`。"""
    return f"{ref.provider}:{ref.id}"


def parse_ref(value: str | None) -> WorkspaceRef | None:
    """只认 docker 容器 ref；空值、旧数据的会话 id 等非 ref 文本一律返回 None。"""
    if not value:
        return None
    provider, sep, ref_id = value.partition(":")
    if not sep or provider != PROVIDER or not ref_id or ":" in ref_id:
        return None
    return WorkspaceRef(provider=provider, id=ref_id)


def ref_from_result(result: Any) -> WorkspaceRef | None:
    """从 AgentRunResult.workspace 取容器 ref；run 没创建/挂接工作区时返回 None。"""
    workspace = getattr(result, "workspace", None)
    ref = getattr(workspace, "ref", None)
    if not isinstance(ref, WorkspaceRef):
        return None
    return ref
