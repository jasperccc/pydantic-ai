"""用户跨会话记忆的查看与删除（记忆本身由 Agent 的 Memory 能力写入）。"""

from __future__ import annotations

from typing import Any

from app.core.exceptions import AppError, ErrorCode


class MemoryService:
    def __init__(self, store: Any | None) -> None:
        self._store = store

    @staticmethod
    def _prefix(user_id: str) -> str:
        return f"{user_id}/"

    def _check_path(self, user_id: str, path: str) -> str:
        clean = (path or "").strip().lstrip("/")
        if (
            not clean
            or ".." in clean.split("/")
            or not clean.startswith(self._prefix(user_id))
        ):
            raise AppError(ErrorCode.VALIDATION_ERROR, "非法的记忆文件路径", 400)
        return clean

    async def list(self, user_id: str) -> list[dict[str, Any]]:
        if self._store is None:
            return []
        prefix = self._prefix(user_id)
        paths = await self._store.list_paths(prefix=prefix, limit=100)
        files: list[dict[str, Any]] = []
        for path in paths:
            file = await self._store.read(path, max_chars=20000)
            if file is None:
                continue
            files.append(
                {
                    "path": path,
                    "name": path.split("/")[-1],
                    "content": file.content,
                    "truncated": file.truncated,
                    "version": file.version,
                }
            )
        return files

    async def delete(self, user_id: str, path: str) -> None:
        if self._store is None:
            return
        clean = self._check_path(user_id, path)
        file = await self._store.read(clean, max_chars=1000)
        if file is None:
            raise AppError(ErrorCode.FILE_NOT_FOUND, "记忆文件不存在", 404)
        await self._store.delete(clean, expected_version=file.version)
