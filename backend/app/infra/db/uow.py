from types import TracebackType
from typing import Self

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.infra.db.repositories.conversations import ConversationRepository
from app.infra.db.repositories.files import FileRepository
from app.infra.db.repositories.runs import RunRepository
from app.infra.db.repositories.users import UserRepository


class SqlAlchemyUnitOfWork:
    """SQLAlchemy 实现的工作单元：进入时建 session 与 repository，退出时关闭，事务由调用方 commit。"""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._session: AsyncSession | None = None
        self.users: UserRepository
        self.conversations: ConversationRepository
        self.runs: RunRepository
        self.files: FileRepository

    async def __aenter__(self) -> Self:
        session = self._session_factory()
        self._session = session
        self.users = UserRepository(session)
        self.conversations = ConversationRepository(session)
        self.runs = RunRepository(session)
        self.files = FileRepository(session)
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if self._session is None:
            return
        try:
            if exc_type is not None:
                await self._session.rollback()
        finally:
            await self._session.close()
            self._session = None

    @property
    def session(self) -> AsyncSession:
        if self._session is None:
            raise RuntimeError("unit of work is not active")
        return self._session

    async def commit(self) -> None:
        await self.session.commit()

    async def rollback(self) -> None:
        await self.session.rollback()

    async def flush(self) -> None:
        await self.session.flush()

    async def refresh(self, instance: object) -> None:
        await self.session.refresh(instance)

    async def ping(self) -> None:
        await self.session.execute(text("SELECT 1"))
