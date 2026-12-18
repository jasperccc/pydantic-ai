from fastapi import Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import User
from app.services.conversation_service import LOCAL_USER_ID


async def current_user(session: AsyncSession = Depends(get_session)) -> User:
    """阶段 1 固定本地用户；阶段 2 换成登录校验。"""
    user = await session.get(User, LOCAL_USER_ID)
    if user is None:
        raise HTTPException(
            status_code=500,
            detail={"code": "local_user_missing", "message": "本地用户不存在，请先运行数据库迁移"},
        )
    return user
