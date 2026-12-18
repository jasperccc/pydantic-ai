"""沙箱回收：闲置会话的容器回收，以及没有会话引用的遗留容器清理。"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from pydantic_ai.messages import WorkspaceRef
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.locks import ConversationLocks
from app.repositories.conversation_repository import ConversationRepository
from app.sandbox.docker import DockerSandbox
from app.sandbox.refs import parse_ref

logger = logging.getLogger(__name__)


@dataclass
class ReapReport:
    idle_destroyed: list[str] = field(default_factory=list)
    orphans_destroyed: list[str] = field(default_factory=list)


class SandboxReaper:
    """定时清理：超过闲置时间的会话容器销毁并清空 workspace_ref（工作区文件保留在卷里，下次新建容器仍能恢复）；
    带 harness 标签但不属于任何会话的孤儿容器（比如 run 失败没来得及记 ref）也一并清掉。"""

    def __init__(
        self,
        *,
        session_factory: async_sessionmaker[AsyncSession],
        sandbox: DockerSandbox,
        locks: ConversationLocks,
        idle_minutes: int = 30,
        interval_seconds: int = 300,
    ) -> None:
        self._session_factory = session_factory
        self._sandbox = sandbox
        self._locks = locks
        self._idle_minutes = idle_minutes
        self._interval_seconds = interval_seconds

    async def run(self) -> None:
        while True:
            try:
                await self.reap_once()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("sandbox reap failed")
            await asyncio.sleep(self._interval_seconds)

    async def reap_once(self, now: datetime | None = None) -> ReapReport:
        now = now or datetime.now(UTC)
        cutoff = now - timedelta(minutes=self._idle_minutes)
        report = ReapReport()

        async with self._session_factory() as db:
            conversations = ConversationRepository(db)
            rows = await conversations.list_with_workspace_ref()
            referenced: set[str] = set()
            for conversation in rows:
                ref = parse_ref(conversation.workspace_ref)
                if ref is None:
                    continue
                last_active = conversation.last_run_at or conversation.created_at
                idle = last_active is not None and last_active <= cutoff
                if idle and not self._locks.is_locked(str(conversation.id)):
                    try:
                        await self._sandbox.destroy(ref)
                    except Exception:
                        logger.warning(
                            "destroy idle sandbox %s failed", ref.id, exc_info=True
                        )
                        referenced.add(ref.id)
                        continue
                    conversation.workspace_ref = None
                    report.idle_destroyed.append(ref.id)
                    continue
                referenced.add(ref.id)
            await db.commit()

        try:
            containers = await self._sandbox.list_containers()
        except Exception:
            logger.warning("list sandbox containers failed", exc_info=True)
            return report

        for container in containers:
            if container.name in referenced or container.name in report.idle_destroyed:
                continue
            # 刚创建、还没来得及把 ref 写进库的容器不动
            if container.created_at is not None and container.created_at > cutoff:
                continue
            try:
                await self._sandbox.destroy(
                    WorkspaceRef(provider="docker", id=container.name)
                )
            except Exception:
                logger.warning(
                    "destroy orphan sandbox %s failed", container.name, exc_info=True
                )
                continue
            report.orphans_destroyed.append(container.name)
        return report
