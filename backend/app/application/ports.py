"""应用层对外依赖的端口定义（Protocol）。

application 层只依赖这里的接口；具体实现全部放在 infra/，由 api/deps.py 组装注入。
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from types import TracebackType
from typing import TYPE_CHECKING, Any, Protocol, Self

if TYPE_CHECKING:
    from pydantic_ai import Agent

    from app.infra.db.models import Conversation, FileRecord, Run, User


@dataclass(frozen=True)
class UsageTotals:
    runs: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


@dataclass(frozen=True)
class StoredOutput:
    """存储层扫描到的产物文件元数据。"""

    path: str  # 相对工作区路径，如 outputs/report.md
    filename: str
    size_bytes: int
    sha256: str


class UserRepository(Protocol):
    async def get(self, user_id: uuid.UUID) -> User | None: ...


class ConversationRepository(Protocol):
    def create(
        self,
        *,
        id: uuid.UUID,
        user_id: uuid.UUID,
        title: str,
        model: str,
        workspace_ref: str,
    ) -> Conversation: ...

    async def get(self, conversation_id: uuid.UUID) -> Conversation | None: ...

    async def get_for_user(
        self, conversation_id: uuid.UUID, user_id: uuid.UUID
    ) -> Conversation | None: ...

    async def list_for_user(
        self, user_id: uuid.UUID, limit: int = 100
    ) -> list[Conversation]: ...

    async def delete(self, conversation: Conversation) -> None: ...


class RunRepository(Protocol):
    def create(
        self,
        *,
        id: uuid.UUID,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
        model: str,
    ) -> Run: ...

    async def get(self, run_id: uuid.UUID) -> Run | None: ...

    async def list_by_conversation(
        self, conversation_id: uuid.UUID, limit: int = 20
    ) -> list[Run]: ...

    async def mark_running_cancelled(
        self, conversation_id: uuid.UUID, now: datetime
    ) -> None: ...

    async def usage_summary(self, conversation_id: uuid.UUID) -> UsageTotals: ...


class FileRepository(Protocol):
    def create(
        self,
        *,
        id: uuid.UUID,
        conversation_id: uuid.UUID,
        run_id: uuid.UUID | None,
        kind: str,
        path: str,
        filename: str,
        mime: str,
        size_bytes: int,
        sha256: str | None,
    ) -> FileRecord: ...

    async def get(self, file_id: uuid.UUID) -> FileRecord | None: ...

    async def list_by_conversation(
        self, conversation_id: uuid.UUID, kind: str | None = None
    ) -> list[FileRecord]: ...

    async def delete(self, record: FileRecord) -> None: ...


class UnitOfWork(Protocol):
    """一次工作单元：持有 repository 集合与事务边界，事务由 application 层 commit。"""

    users: UserRepository
    conversations: ConversationRepository
    runs: RunRepository
    files: FileRepository

    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None: ...

    async def commit(self) -> None: ...

    async def rollback(self) -> None: ...

    async def flush(self) -> None: ...

    async def refresh(self, instance: Any) -> None: ...

    async def ping(self) -> None: ...


class Storage(Protocol):
    """工作区文件存储抽象。阶段 1 是本地目录，阶段 2 换成沙箱 / 对象存储。"""

    def ensure_workspace(self, conversation_id: str) -> None: ...

    def workspace_path(self, conversation_id: str) -> Path:
        """本地工作区目录（阶段 1 给 LocalWorkspace 用；阶段 2 由沙箱工厂替换）。"""
        ...

    def delete_workspace(self, conversation_id: str) -> None: ...

    def save_input(self, conversation_id: str, filename: str, data: bytes) -> None: ...

    def input_exists(self, conversation_id: str, filename: str) -> bool: ...

    def list_outputs(self, conversation_id: str) -> list[StoredOutput]: ...

    def read(self, conversation_id: str, rel_path: str) -> bytes: ...

    def build_zip(
        self, conversation_id: str, items: Sequence[tuple[str, str]]
    ) -> bytes: ...


class Locks(Protocol):
    async def acquire(self, conversation_id: str) -> None: ...

    def release(self, conversation_id: str) -> None: ...

    def drop(self, conversation_id: str) -> None: ...


class AgentFactory(Protocol):
    async def get(self, conversation_id: str) -> Agent: ...

    def drop(self, conversation_id: str) -> None: ...


class ConversationHistory(Protocol):
    @property
    def raw_store(self) -> Any: ...

    async def load_messages(
        self, conversation_id: str, scope: str
    ) -> list[dict[str, Any]]: ...

    async def delete(self, conversation_id: str, scope: str) -> None: ...
