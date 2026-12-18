"""审批相关用例：记录挂起的审批、列出待审批、记住“本次会话内总是允许”、把用户答复转成 DeferredToolResults。"""

from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from pydantic_ai import DeferredToolRequests, DeferredToolResults, ToolDenied
from pydantic_ai.tools import DeferredToolApprovalResult
from pydantic_ai_harness.permissions import (
    RememberedApproval,
    approval_metadata,
    permission_requests,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.permissions import command_reason
from app.core.exceptions import ApprovalNotFound, ConversationNotFound
from app.models import PendingApproval
from app.repositories.approval_repository import ApprovalRepository
from app.repositories.audit_repository import AuditRepository
from app.repositories.conversation_repository import ConversationRepository

logger = logging.getLogger(__name__)

TIMEOUT_MESSAGE = (
    "审批超时（10 分钟无人响应），该操作未执行。请换用不需要审批的方案，"
    "或说明未完成项并收尾。"
)


@dataclass(frozen=True)
class ApprovalAnswer:
    """前端对一条审批的答复。"""

    tool_call_id: str
    approved: bool
    reason: str | None = None


def _fallback_subject(call) -> str:
    try:
        args = call.args_as_dict()
    except (ValueError, TypeError):
        return ""
    if isinstance(args, dict):
        for key in ("command", "path", "url"):
            value = args.get(key)
            if isinstance(value, str) and value:
                return value
    return json.dumps(args, ensure_ascii=False)[:2000]


def deferred_subjects(deferred: DeferredToolRequests) -> dict[str, tuple[str, str]]:
    """call_id → (subject, reason)：Permissions 挂起的用规则里的命令/路径和原因，其余用参数兜底。"""
    result: dict[str, tuple[str, str]] = {}
    for request in permission_requests(deferred):
        reason = request.reason
        if request.action == "command":
            # harness 自带原因是英文通用文案，换成按命令匹配的中文说明
            reason = command_reason(request.subject)
        result[request.call.tool_call_id] = (request.subject, reason)
    for call in deferred.approvals:
        if call.tool_call_id not in result:
            result[call.tool_call_id] = (_fallback_subject(call), "")
    return result


def deferred_from_result(result) -> DeferredToolRequests | None:
    output = getattr(result, "output", None)
    return output if isinstance(output, DeferredToolRequests) else None


async def record_pending(
    db: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    user_id: uuid.UUID,
    deferred: DeferredToolRequests,
    timeout_minutes: int,
    now: datetime | None = None,
) -> list[PendingApproval]:
    """把 run 结束时挂起的审批写进 pending_approvals（旧的 pending 标记为 superseded）。不 commit。"""
    now = now or datetime.now(UTC)
    repo = ApprovalRepository(db)
    await repo.supersede_pending(conversation_id, now)
    subjects = deferred_subjects(deferred)
    rows: list[PendingApproval] = []
    for call in deferred.approvals:
        subject, reason = subjects.get(call.tool_call_id, ("", ""))
        rows.append(
            repo.create_pending(
                conversation_id=conversation_id,
                user_id=user_id,
                tool_call_id=call.tool_call_id,
                tool_name=call.tool_name,
                subject=subject,
                reason=reason,
                expires_at=now + timedelta(minutes=timeout_minutes),
            )
        )
    return rows


def build_timeout_results(rows: list[PendingApproval]) -> DeferredToolResults:
    """超时自动拒绝：给每条挂起的审批返回 ToolDenied，模型会收到可读的拒绝原因并继续收尾。"""
    approvals: dict[str, bool | DeferredToolApprovalResult] = {
        row.tool_call_id: ToolDenied(message=TIMEOUT_MESSAGE) for row in rows
    }
    return DeferredToolResults(approvals=approvals)


class ApprovalService:
    """会话内审批：列表、记住“总是允许”、把答复落库并生成 DeferredToolResults。"""

    def __init__(
        self,
        db: AsyncSession,
        *,
        approvals: ApprovalRepository,
        conversations: ConversationRepository,
        timeout_minutes: int = 10,
    ) -> None:
        self._db = db
        self._approvals = approvals
        self._conversations = conversations
        self._timeout_minutes = timeout_minutes

    async def _require_owned_conversation(
        self, conversation_id: uuid.UUID, user_id: uuid.UUID
    ):
        conversation = await self._conversations.get_for_user(conversation_id, user_id)
        if conversation is None:
            raise ConversationNotFound()
        return conversation

    async def list_pending(
        self, conversation_id: uuid.UUID, user_id: uuid.UUID
    ) -> list[PendingApproval]:
        await self._require_owned_conversation(conversation_id, user_id)
        return await self._approvals.list_pending(conversation_id)

    async def remember(
        self, conversation_id: uuid.UUID, user_id: uuid.UUID, tool_call_id: str
    ) -> None:
        await self._require_owned_conversation(conversation_id, user_id)
        row = await self._approvals.get_pending(conversation_id, tool_call_id)
        if row is None:
            raise ApprovalNotFound()
        row.remember = True
        AuditRepository(self._db).record(
            user_id=user_id,
            conversation_id=conversation_id,
            action="approval.remembered",
            detail={
                "tool_call_id": row.tool_call_id,
                "tool_name": row.tool_name,
                "subject": row.subject,
            },
        )
        await self._db.commit()

    async def supersede_pending(self, conversation_id: uuid.UUID) -> None:
        """用户没有回答审批而是直接发了新消息：旧审批作废。"""
        await self._approvals.supersede_pending(conversation_id, datetime.now(UTC))
        await self._db.commit()

    async def prepare_results(
        self,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
        answers: list[ApprovalAnswer],
        now: datetime | None = None,
    ) -> tuple[DeferredToolResults, list[RememberedApproval]]:
        """把前端答复落库：批准/拒绝状态、记住的权限；生成带审批人元数据的 DeferredToolResults。"""
        await self._require_owned_conversation(conversation_id, user_id)
        now = now or datetime.now(UTC)
        call_ids = [a.tool_call_id for a in answers]
        pending_rows = await self._approvals.list_pending_by_call_ids(
            conversation_id, call_ids
        )
        by_call = {row.tool_call_id: row for row in pending_rows}
        approvals: dict[str, bool | DeferredToolApprovalResult] = {}
        metadata: dict[str, dict] = {}
        remembered: list[RememberedApproval] = []

        audit = AuditRepository(self._db)
        for answer in answers:
            row = by_call.get(answer.tool_call_id)
            if answer.approved:
                remember = bool(row.remember) if row is not None else False
                approvals[answer.tool_call_id] = True
                metadata[answer.tool_call_id] = approval_metadata(
                    "person", remember=remember
                )
                if remember and row is not None:
                    added = await self._approvals.add_remembered(
                        conversation_id, row.tool_name, row.subject
                    )
                    if added is not None:
                        remembered.append(
                            RememberedApproval(
                                str(conversation_id), row.tool_name, row.subject
                            )
                        )
                if row is not None:
                    row.status = "approved"
                    row.decided_at = now
                audit.record(
                    user_id=user_id,
                    conversation_id=conversation_id,
                    action="approval.approved",
                    detail={
                        "tool_call_id": answer.tool_call_id,
                        "tool_name": row.tool_name if row is not None else "",
                        "subject": row.subject if row is not None else "",
                        "remember": remember,
                    },
                )
            else:
                if answer.reason:
                    approvals[answer.tool_call_id] = ToolDenied(message=answer.reason)
                else:
                    approvals[answer.tool_call_id] = False
                if row is not None:
                    row.status = "denied"
                    row.decided_at = now
                audit.record(
                    user_id=user_id,
                    conversation_id=conversation_id,
                    action="approval.denied",
                    detail={
                        "tool_call_id": answer.tool_call_id,
                        "tool_name": row.tool_name if row is not None else "",
                        "subject": row.subject if row is not None else "",
                        "reason": answer.reason,
                    },
                )

        await self._db.commit()
        return DeferredToolResults(approvals=approvals, metadata=metadata), remembered
