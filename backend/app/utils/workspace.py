"""工作区目录 key：普通会话用自己的 conversation_id；加入项目后多个会话共享项目目录。"""

from __future__ import annotations

import uuid


def workspace_key(
    conversation_id: uuid.UUID | str, project_id: uuid.UUID | str | None
) -> str:
    return str(project_id) if project_id else str(conversation_id)
