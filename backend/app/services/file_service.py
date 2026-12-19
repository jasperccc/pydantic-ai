from __future__ import annotations

import hashlib
import logging
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import (
    ConversationNotFound,
    DownloadLinkInvalid,
    FileNotFound,
    FileTooLarge,
    InvalidFile,
    UploadQuotaExceeded,
)
from app.models import FileRecord
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.file_repository import FileRepository
from app.storage.local import LocalStorage
from app.utils.files import ensure_allowed, ensure_content_matches, guess_mime
from app.utils.naming import next_unique_name, sanitize_filename
from app.utils.scan import scan_text_upload
from app.utils.signing import sign_download, verify_download
from app.utils.workspace import workspace_key

logger = logging.getLogger(__name__)

CHUNK_SIZE = 1024 * 1024


@dataclass
class SignedDownload:
    url: str
    expires_at: datetime
    expires_in: int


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
    workspace_key: str | None = None,
) -> list[FileRecord]:
    """把 outputs/ 里的文件与 files 表对账：新增、更新、删除失效记录。不 commit，由调用方统一提交。"""
    stored = storage.list_outputs(workspace_key or str(conversation_id))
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
        download_secret: str,
        download_ttl_seconds: int = 300,
    ) -> None:
        self._db = db
        self._conversations = conversations
        self._files = files
        self._storage = storage
        self._download_secret = download_secret
        self._download_ttl_seconds = download_ttl_seconds

    async def _get_owned_conversation(
        self,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
        *,
        for_update: bool = False,
    ):
        conversation = await self._conversations.get_for_user(
            conversation_id, user_id, for_update=for_update
        )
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
        conversation = await self._get_owned_conversation(
            conversation_id, user_id, for_update=True
        )
        original = sanitize_filename(filename or "file")
        ensure_allowed(original)
        data = await _read_limited(read, settings.max_upload_mb)
        ensure_content_matches(original, data)
        threat = scan_text_upload(original, data)
        if threat is not None:
            raise InvalidFile(
                f"文件 {original} 包含疑似提示注入或隐藏内容（{threat}），请清理后再上传"
            )

        cid = workspace_key(str(conversation_id), conversation.project_id)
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

    async def delete_input(self, file_id: uuid.UUID, user_id: uuid.UUID) -> None:
        """删除用户上传的输入文件（仅限 kind=input，产物由 reconcile_outputs 管理）。"""
        row = await self._files.get(file_id)
        if row is None:
            raise FileNotFound()
        conversation = await self._conversations.get_for_user(
            row.conversation_id, user_id, for_update=True
        )
        if conversation is None:
            raise FileNotFound()
        if row.kind != "input":
            raise InvalidFile("只能删除上传的输入文件")
        # 等待会话锁期间，项目或原输入可能已删除，不能按旧路径误删同名新文件。
        inputs = await self._files.list_by_conversation(
            row.conversation_id, kind="input"
        )
        if not any(item.id == file_id for item in inputs):
            raise FileNotFound()
        self._storage.delete_input(
            workspace_key(str(row.conversation_id), conversation.project_id), row.path
        )
        await self._files.delete(row)
        await self._db.commit()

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
        return row, self._read_workspace_file(row, conversation.project_id)

    def _read_workspace_file(
        self, row: FileRecord, project_id: uuid.UUID | None
    ) -> bytes:
        key = workspace_key(row.conversation_id, project_id)
        return self._storage.read(key, row.path)

    async def build_outputs_zip(
        self, conversation_id: uuid.UUID, user_id: uuid.UUID
    ) -> bytes:
        conversation = await self._get_owned_conversation(conversation_id, user_id)
        rows = await self._files.list_by_conversation(conversation_id, kind="output")
        return self._storage.build_zip(
            workspace_key(str(conversation_id), conversation.project_id),
            [(row.path, row.filename) for row in rows],
        )

    async def create_download_url(
        self, file_id: uuid.UUID, user_id: uuid.UUID, now: datetime | None = None
    ) -> SignedDownload:
        """为已登录用户自己的文件生成短时效签名下载链接。"""
        row = await self._files.get(file_id)
        if row is None:
            raise FileNotFound()
        conversation = await self._conversations.get_for_user(
            row.conversation_id, user_id
        )
        if conversation is None:
            raise FileNotFound()
        now = now or datetime.now(UTC)
        expires = int(now.timestamp()) + self._download_ttl_seconds
        signature = sign_download(str(file_id), expires, self._download_secret)
        return SignedDownload(
            url=f"/api/downloads/{file_id}?expires={expires}&sig={signature}",
            expires_at=datetime.fromtimestamp(expires, UTC),
            expires_in=self._download_ttl_seconds,
        )

    async def read_signed(
        self,
        file_id: uuid.UUID,
        expires: int,
        signature: str,
        now: datetime | None = None,
    ) -> tuple[FileRecord, bytes]:
        """校验签名与过期时间后读取文件（无需 Cookie）；文件被删除或会话被删则 404。"""
        if not verify_download(
            str(file_id), expires, signature, self._download_secret, now
        ):
            raise DownloadLinkInvalid()
        row = await self._files.get(file_id)
        if row is None:
            raise FileNotFound()
        conversation = await self._conversations.get(row.conversation_id)
        if conversation is None or conversation.status != "active":
            raise FileNotFound()
        return row, self._read_workspace_file(row, conversation.project_id)
