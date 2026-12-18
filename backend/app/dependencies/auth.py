import uuid

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import LocalUserMissing
from app.dependencies.database import get_db
from app.models import User
from app.repositories.user_repository import UserRepository


async def current_user(db: AsyncSession = Depends(get_db)) -> User:
    """阶段 1 固定本地用户；阶段 2 换成登录校验。"""
    user = await UserRepository(db).get(uuid.UUID(settings.local_user_id))
    if user is None:
        raise LocalUserMissing()
    return user
