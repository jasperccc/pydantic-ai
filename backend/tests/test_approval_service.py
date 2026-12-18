import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from pydantic_ai import DeferredToolRequests, ToolDenied
from pydantic_ai.messages import ToolCallPart
from pydantic_ai_harness.permissions import RememberedApproval

from app.core.exceptions import ApprovalNotFound
from app.services.approval_service import (
    TIMEOUT_MESSAGE,
    ApprovalAnswer,
    ApprovalService,
    build_timeout_results,
    deferred_subjects,
)
from tests.fakes import FakeConversationRepo, FakeDb

USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
NOW = datetime(2026, 12, 19, 12, 0, tzinfo=UTC)


class FakeApprovalRepo:
    def __init__(self):
        self.rows = []
        self.remembered = []

    def create_pending(
        self,
        *,
        conversation_id,
        user_id,
        tool_call_id,
        tool_name,
        subject,
        reason,
        expires_at,
    ):
        row = SimpleNamespace(
            id=uuid.uuid4(),
            conversation_id=conversation_id,
            user_id=user_id,
            tool_call_id=tool_call_id,
            tool_name=tool_name,
            subject=subject,
            reason=reason,
            status="pending",
            remember=False,
            expires_at=expires_at,
            decided_at=None,
            created_at=NOW,
        )
        self.rows.append(row)
        return row

    async def list_pending(self, conversation_id):
        return [
            r
            for r in self.rows
            if r.conversation_id == conversation_id and r.status == "pending"
        ]

    async def get_pending(self, conversation_id, tool_call_id):
        for row in self.rows:
            if (
                row.conversation_id == conversation_id
                and row.tool_call_id == tool_call_id
                and row.status == "pending"
            ):
                return row
        return None

    async def list_pending_by_call_ids(self, conversation_id, tool_call_ids):
        return [
            r
            for r in self.rows
            if r.conversation_id == conversation_id
            and r.tool_call_id in tool_call_ids
            and r.status == "pending"
        ]

    async def add_remembered(self, conversation_id, tool_name, subject):
        if any(
            r.conversation_id == conversation_id
            and r.tool_name == tool_name
            and r.subject == subject
            for r in self.remembered
        ):
            return None
        row = SimpleNamespace(
            conversation_id=conversation_id, tool_name=tool_name, subject=subject
        )
        self.remembered.append(row)
        return row


def make_deferred(call_id="c1", command="git push", reason="推送到远程仓库"):
    call = ToolCallPart(
        tool_name="shell", args={"command": command}, tool_call_id=call_id
    )
    metadata = {
        call_id: {
            "permissions": {
                "action": "command",
                "subject": command,
                "reason": reason,
                "person_only": False,
                "protected_matches": [],
            }
        }
    }
    return DeferredToolRequests(approvals=[call], metadata=metadata)


def make_service(rows=None):
    db = FakeDb()
    conversations = FakeConversationRepo()
    conversation = conversations.create(
        id=uuid.uuid4(),
        user_id=USER_ID,
        title="新会话",
        model="deepseek:deepseek-v4-pro",
        workspace_ref=None,
    )
    repo = FakeApprovalRepo()
    if rows:
        repo.rows.extend(rows)
    service = ApprovalService(
        db, approvals=repo, conversations=conversations, timeout_minutes=10
    )
    return service, repo, db, conversation


def make_row(conversation_id, call_id="c1", remember=False):
    return SimpleNamespace(
        id=uuid.uuid4(),
        conversation_id=conversation_id,
        user_id=USER_ID,
        tool_call_id=call_id,
        tool_name="shell",
        subject="git push",
        reason="推送到远程仓库",
        status="pending",
        remember=remember,
        expires_at=NOW + timedelta(minutes=10),
        decided_at=None,
        created_at=NOW,
    )


def test_deferred_subjects_uses_permission_metadata_and_falls_back_to_args():
    deferred = make_deferred("c1", "git push", "推送到远程仓库")
    other = ToolCallPart(
        tool_name="read_file", args={"path": "a.txt"}, tool_call_id="c2"
    )
    deferred.approvals.append(other)

    subjects = deferred_subjects(deferred)

    assert subjects["c1"] == ("git push", "把提交推送到远程仓库")
    assert subjects["c2"] == ("a.txt", "")


def test_build_timeout_results_denies_with_readable_message():
    conversation_id = uuid.uuid4()
    results = build_timeout_results([make_row(conversation_id, "c1")])

    assert isinstance(results.approvals["c1"], ToolDenied)
    assert results.approvals["c1"].message == TIMEOUT_MESSAGE
    assert "超时" in TIMEOUT_MESSAGE


@pytest.mark.asyncio
async def test_prepare_results_approve_and_remember():
    service, repo, db, conversation = make_service()
    row = make_row(conversation.id, remember=True)
    repo.rows.append(row)

    results, remembered = await service.prepare_results(
        conversation.id,
        USER_ID,
        [ApprovalAnswer(tool_call_id="c1", approved=True)],
        now=NOW,
    )

    assert results.approvals["c1"] is True
    metadata = results.metadata["c1"]
    assert metadata["approval"] == {"approved_by": "person", "remember": True}
    assert row.status == "approved"
    assert row.decided_at == NOW
    assert remembered == [RememberedApproval(str(conversation.id), "shell", "git push")]
    assert repo.remembered[0].subject == "git push"
    assert db.commits == 1
    audit = db.added[-1]
    assert audit.action == "approval.approved"
    assert audit.user_id == USER_ID
    assert audit.detail["tool_call_id"] == "c1"
    assert audit.detail["remember"] is True


@pytest.mark.asyncio
async def test_prepare_results_deny_with_reason():
    service, repo, _db, conversation = make_service()
    row = make_row(conversation.id)
    repo.rows.append(row)

    results, remembered = await service.prepare_results(
        conversation.id,
        USER_ID,
        [ApprovalAnswer(tool_call_id="c1", approved=False, reason="不允许推送")],
        now=NOW,
    )

    assert isinstance(results.approvals["c1"], ToolDenied)
    assert results.approvals["c1"].message == "不允许推送"
    assert results.metadata == {}
    assert remembered == []
    assert row.status == "denied"
    audit = _db.added[-1]
    assert audit.action == "approval.denied"
    assert audit.detail["reason"] == "不允许推送"


@pytest.mark.asyncio
async def test_prepare_results_plain_approve_without_remember():
    service, repo, _, conversation = make_service()
    row = make_row(conversation.id, remember=False)
    repo.rows.append(row)

    results, remembered = await service.prepare_results(
        conversation.id,
        USER_ID,
        [ApprovalAnswer(tool_call_id="c1", approved=True)],
        now=NOW,
    )

    assert results.metadata["c1"]["approval"] == {
        "approved_by": "person",
        "remember": False,
    }
    assert remembered == []
    assert repo.remembered == []


@pytest.mark.asyncio
async def test_remember_marks_pending_row_and_missing_raises():
    service, repo, db, conversation = make_service()
    row = make_row(conversation.id)
    repo.rows.append(row)

    await service.remember(conversation.id, USER_ID, "c1")
    assert row.remember is True
    assert db.commits == 1
    assert db.added[-1].action == "approval.remembered"

    with pytest.raises(ApprovalNotFound):
        await service.remember(conversation.id, USER_ID, "missing")
