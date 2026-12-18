from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    AccountDisabled,
    EmailTaken,
    InvalidAuthInput,
    InvalidCredentials,
    Unauthenticated,
)
from app.models import User
from app.repositories.auth_session_repository import AuthSessionRepository
from app.repositories.user_repository import UserRepository
from app.utils.passwords import hash_password, verify_password
from app.utils.tokens import hash_session_token, new_session_token

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LENGTH = 8
MAX_EMAIL_LENGTH = 254
MAX_DISPLAY_NAME_LENGTH = 50


def normalize_email(email: str) -> str:
    return email.strip().lower()


def validate_email(email: str) -> None:
    if not email or len(email) > MAX_EMAIL_LENGTH or not _EMAIL_RE.match(email):
        raise InvalidAuthInput("请输入有效的邮箱地址")


def validate_password(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise InvalidAuthInput(f"密码至少需要 {MIN_PASSWORD_LENGTH} 位")


class AuthService:
    """注册、登录、会话校验与退出。密码只存哈希，会话 token 只存哈希。"""

    def __init__(
        self,
        db: AsyncSession,
        *,
        users: UserRepository,
        sessions: AuthSessionRepository,
        session_ttl_days: int = 30,
    ) -> None:
        self._db = db
        self._users = users
        self._sessions = sessions
        self._session_ttl = timedelta(days=session_ttl_days)

    def _issue_session(self, user_id: uuid.UUID) -> str:
        token = new_session_token()
        self._sessions.create(
            id=uuid.uuid4(),
            user_id=user_id,
            token_hash=hash_session_token(token),
            expires_at=datetime.now(UTC) + self._session_ttl,
        )
        return token

    async def register(
        self, email: str, password: str, display_name: str | None = None
    ) -> tuple[User, str]:
        email = normalize_email(email)
        validate_email(email)
        validate_password(password)
        if await self._users.get_by_email(email) is not None:
            raise EmailTaken()
        name = (display_name or "").strip()[:MAX_DISPLAY_NAME_LENGTH]
        if not name:
            name = email.split("@", 1)[0]
        user = self._users.create(
            id=uuid.uuid4(),
            email=email,
            password_hash=hash_password(password),
            display_name=name,
        )
        await self._db.flush()  # 先落 users 行，再插 auth_sessions 外键
        token = self._issue_session(user.id)
        await self._db.commit()
        await self._db.refresh(user)
        return user, token

    async def login(self, email: str, password: str) -> tuple[User, str]:
        email = normalize_email(email)
        user = await self._users.get_by_email(email) if email else None
        if (
            user is None
            or not user.password_hash
            or not verify_password(password, user.password_hash)
        ):
            raise InvalidCredentials()
        if not user.is_active:
            raise AccountDisabled()
        token = self._issue_session(user.id)
        await self._db.commit()
        return user, token

    async def authenticate(self, token: str | None) -> User:
        if not token:
            raise Unauthenticated()
        auth_session = await self._sessions.get_by_token_hash(hash_session_token(token))
        if auth_session is None:
            raise Unauthenticated()
        if auth_session.expires_at <= datetime.now(UTC):
            await self._sessions.delete(auth_session)
            await self._db.commit()
            raise Unauthenticated()
        user = await self._users.get(auth_session.user_id)
        if user is None or not user.is_active:
            raise Unauthenticated()
        return user

    async def logout(self, token: str | None) -> None:
        if not token:
            return
        auth_session = await self._sessions.get_by_token_hash(hash_session_token(token))
        if auth_session is not None:
            await self._sessions.delete(auth_session)
            await self._db.commit()
