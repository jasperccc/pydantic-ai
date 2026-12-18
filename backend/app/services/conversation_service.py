import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import Conversation, Run
from app.schemas import UsageSummary
from app.services import workspace_service

LOCAL_USER_ID = uuid.UUID(settings.local_user_id)


async def create_conversation(session: AsyncSession, user_id: uuid.UUID) -> Conversation:
    cid = uuid.uuid4()
    conv = Conversation(
        id=cid,
        user_id=user_id,
        title="新会话",
        model=settings.default_model,
        workspace_ref=str(cid),
    )
    session.add(conv)
    await session.commit()
    await session.refresh(conv)
    workspace_service.ensure_workspace(str(cid))
    return conv


async def list_conversations(session: AsyncSession, user_id: uuid.UUID, limit: int = 100) -> list[Conversation]:
    stmt = (
        select(Conversation)
        .where(Conversation.user_id == user_id, Conversation.status == "active")
        .order_by(Conversation.updated_at.desc())
        .limit(limit)
    )
    return list((await session.execute(stmt)).scalars().all())


async def get_conversation(session: AsyncSession, conversation_id: uuid.UUID, user_id: uuid.UUID) -> Conversation | None:
    stmt = select(Conversation).where(
        Conversation.id == conversation_id,
        Conversation.user_id == user_id,
        Conversation.status == "active",
    )
    return (await session.execute(stmt)).scalar_one_or_none()


async def usage_summary(session: AsyncSession, conversation_id: uuid.UUID) -> UsageSummary:
    row = (
        await session.execute(
            select(
                func.count(Run.id),
                func.coalesce(func.sum(Run.input_tokens), 0),
                func.coalesce(func.sum(Run.output_tokens), 0),
                func.coalesce(func.sum(Run.cost_usd), 0),
            ).where(Run.conversation_id == conversation_id)
        )
    ).one()
    return UsageSummary(runs=int(row[0] or 0), input_tokens=int(row[1] or 0), output_tokens=int(row[2] or 0), cost_usd=float(row[3] or 0))


def set_title_from_prompt(conv: Conversation, text: str) -> None:
    if conv.title == "新会话" and text:
        clean = " ".join(text.split())
        if clean:
            conv.title = clean[:20]
