from __future__ import annotations

import hashlib
import logging
import uuid
from collections.abc import Awaitable, Callable

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import (
    ConversationNotFound,
    FileNotFound,
    FileTooLarge,
    UploadQuotaExceeded,
)
from app.models import FileRecord
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.file_repository import FileRepository
from app.storage.local import LocalStorage
from app.utils.files import ensure_allowed, guess_mime
from app.utils.naming import next_unique_name, sanitize_filename

logger = logging.getLogger(__name__)

CHUNK_SIZE = 1024 * 1024


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


async def _read_limited(read: Callable[[int], Awaitable[bytes]], max_mb: int) -> bytes:
    max_bytes = max_mb * 1024 * 1024
    data = bytearray()
    while True:
        chunk = await read(CHUNK_SIZE)
        if not chunk:
            break
        data.extend(chunk)
        if len(data) > max_bytes:
            raise FileTooLarge(f"文件超过 {max_mb}MB 上限")
    return bytes(data)


async def reconcile_outputs(
    db: AsyncSession,
    files: FileRepository,
    storage: LocalStorage,
    conversation_id: uuid.UUID,
    run_id: uuid.UUID | None = None,
) -> list[FileRecord]:
    """把 outputs/ 里的文件与 files 表对账：新增、更新、删除失效记录。不 commit，由调用方统一提交。"""
    stored = storage.list_outputs(str(conversation_id))
    existing = await files.list_by_conversation(conversation_id, kind="output")
    by_path = {row.path: row for row in existing}

    for item in stored:
        row = by_path.pop(item.path, None)
        if row is None:
            files.create(
                id=uuid.uuid4(),
                conversation_id=conversation_id,
                run_id=run_id,
                kind="output",
                path=item.path,
                filename=item.filename,
                mime=guess_mime(item.filename),
                size_bytes=item.size_bytes,
                sha256=item.sha256,
            )
        else:
            row.filename = item.filename
            row.mime = guess_mime(item.filename)
            row.size_bytes = item.size_bytes
            row.sha256 = item.sha256
            if run_id is not None:
                row.run_id = run_id

    for stale in by_path.values():
        await files.delete(stale)

    await db.flush()
    return await files.list_by_conversation(conversation_id, kind="output")


class FileService:
    """文件相关用例：上传（配额/命名/落盘）、列表、读取（校验归属）、打包下载。"""

    def __init__(
        self,
        db: AsyncSession,
        *,
        conversations: ConversationRepository,
        files: FileRepository,
        storage: LocalStorage,
    ) -> None:
        self._db = db
        self._conversations = conversations
        self._files = files
        self._storage = storage

    async def _get_owned_conversation(
        self, conversation_id: uuid.UUID, user_id: uuid.UUID
    ):
        conversation = await self._conversations.get_for_user(conversation_id, user_id)
        if conversation is None:
            raise ConversationNotFound()
        return conversation

    async def save_upload(
        self,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
        filename: str,
        read: Callable[[int], Awaitable[bytes]],
    ) -> FileRecord:
        await self._get_owned_conversation(conversation_id, user_id)
        original = sanitize_filename(filename or "file")
        ensure_allowed(original)
        data = await _read_limited(read, settings.max_upload_mb)

        cid = str(conversation_id)
        existing = await self._files.list_by_conversation(conversation_id, kind="input")
        if len(existing) >= settings.max_files_per_conversation:
            raise UploadQuotaExceeded(
                f"每个会话最多上传 {settings.max_files_per_conversation} 个文件"
            )
        total_bytes = sum(row.size_bytes for row in existing) + len(data)
        if total_bytes > settings.max_total_upload_mb * 1024 * 1024:
            raise UploadQuotaExceeded(
                f"每个会话上传总大小不能超过 {settings.max_total_upload_mb}MB"
            )

        def exists(name: str) -> bool:
            return self._storage.input_exists(cid, name) or any(
                row.path == f"inputs/{name}" for row in existing
            )

        candidate = next_unique_name(original, exists)
        self._storage.save_input(cid, candidate, data)
        digest = _sha256(data)
        row = self._files.create(
            id=uuid.uuid4(),
            conversation_id=conversation_id,
            run_id=None,
            kind="input",
            path=f"inputs/{candidate}",
            filename=candidate,
            mime=guess_mime(candidate),
            size_bytes=len(data),
            sha256=digest,
        )
        await self._db.commit()
        await self._db.refresh(row)
        return row

    async def list(
        self, conversation_id: uuid.UUID, user_id: uuid.UUID, kind: str | None = None
    ) -> list[FileRecord]:
        await self._get_owned_conversation(conversation_id, user_id)
        return await self._files.list_by_conversation(conversation_id, kind=kind)

    async def read_owned(
        self, file_id: uuid.UUID, user_id: uuid.UUID
    ) -> tuple[FileRecord, bytes]:
        row = await self._files.get(file_id)
        if row is None:
            raise FileNotFound()
        conversation = await self._conversations.get_for_user(
            row.conversation_id, user_id
        )
        if conversation is None:
            raise FileNotFound()
        data = self._storage.read(str(row.conversation_id), row.path)
        return row, data

    async def build_outputs_zip(
        self, conversation_id: uuid.UUID, user_id: uuid.UUID
    ) -> bytes:
        await self._get_owned_conversation(conversation_id, user_id)
        rows = await self._files.list_by_conversation(conversation_id, kind="output")
        return self._storage.build_zip(
            str(conversation_id), [(row.path, row.filename) for row in rows]
        )
