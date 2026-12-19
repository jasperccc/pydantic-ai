import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Conversation, FileRecord


class FileRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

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
    ) -> FileRecord:
        record = FileRecord(
            id=id,
            conversation_id=conversation_id,
            run_id=run_id,
            kind=kind,
            path=path,
            filename=filename,
            mime=mime,
            size_bytes=size_bytes,
            sha256=sha256,
        )
        self._session.add(record)
        return record

    async def get(self, file_id: uuid.UUID) -> FileRecord | None:
        return await self._session.get(FileRecord, file_id)

    async def list_by_conversation(
        self, conversation_id: uuid.UUID, kind: str | None = None
    ) -> list[FileRecord]:
        stmt = select(FileRecord).where(FileRecord.conversation_id == conversation_id)
        if kind:
            stmt = stmt.where(FileRecord.kind == kind)
        stmt = stmt.order_by(FileRecord.kind, FileRecord.path)
        return list((await self._session.execute(stmt)).scalars().all())

    async def list_by_project(self, project_id: uuid.UUID) -> list[FileRecord]:
        stmt = (
            select(FileRecord)
            .join(Conversation, FileRecord.conversation_id == Conversation.id)
            .where(Conversation.project_id == project_id)
            .order_by(FileRecord.kind, FileRecord.path)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def delete_for_conversations(self, conversation_ids: list[uuid.UUID]) -> None:
        await self._session.execute(
            delete(FileRecord).where(FileRecord.conversation_id.in_(conversation_ids))
        )

    async def delete(self, record: FileRecord) -> None:
        await self._session.delete(record)
