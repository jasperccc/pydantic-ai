import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuthSession


class AuthSessionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def create(
        self,
        *,
        id: uuid.UUID,
        user_id: uuid.UUID,
        token_hash: str,
        expires_at,
    ) -> AuthSession:
        auth_session = AuthSession(
            id=id,
            user_id=user_id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        self._session.add(auth_session)
        return auth_session

    async def get_by_token_hash(self, token_hash: str) -> AuthSession | None:
        stmt = select(AuthSession).where(AuthSession.token_hash == token_hash)
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def delete(self, auth_session: AuthSession) -> None:
        await self._session.delete(auth_session)
