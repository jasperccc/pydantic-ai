from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import SessionLocal


async def get_db() -> AsyncIterator[AsyncSession]:
    """每个请求一个 session；关闭时未提交的事务自动回滚。"""
    async with SessionLocal() as db:
        yield db
