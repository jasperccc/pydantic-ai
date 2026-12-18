import uuid

import pytest

from app.application.file_service import FileService
from app.core.config import settings
from app.domain.errors import (
    ConversationNotFound,
    FileMissing,
    FileNotFound,
    FileTooLarge,
    UnsupportedFileType,
    UploadQuotaExceeded,
)
from app.infra.storage.local import LocalStorage
from tests.fakes import FakeUoW

USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


def make_reader(data: bytes):
    sent = False

    async def read(size: int) -> bytes:
        nonlocal sent
        if sent:
            return b""
        sent = True
        return data

    return read


@pytest.fixture
def env(tmp_path):
    uow = FakeUoW()
    storage = LocalStorage(tmp_path)
    conversation = uow.conversations.create(
        id=uuid.uuid4(),
        user_id=USER_ID,
        title="新会话",
        model="deepseek:deepseek-v4-pro",
        workspace_ref="x",
    )
    storage.ensure_workspace(str(conversation.id))
    service = FileService(uow, storage=storage)
    return uow, storage, conversation, service


@pytest.mark.asyncio
async def test_upload_success_and_dedupe(env):
    uow, _, conversation, service = env
    row = await service.save_upload(
        conversation.id, USER_ID, "data.csv", make_reader(b"a,b\n1,2\n")
    )
    assert row.path == "inputs/data.csv"
    assert row.kind == "input"
    assert row.size_bytes == 8
    assert uow.commits == 1

    row2 = await service.save_upload(
        conversation.id, USER_ID, "data.csv", make_reader(b"x")
    )
    assert row2.path == "inputs/data-2.csv"


@pytest.mark.asyncio
async def test_upload_rejects_bad_extension(env):
    uow, _, conversation, service = env
    with pytest.raises(UnsupportedFileType):
        await service.save_upload(
            conversation.id, USER_ID, "run.exe", make_reader(b"x")
        )
    assert uow.commits == 0


@pytest.mark.asyncio
async def test_upload_rejects_too_large(env, monkeypatch):
    uow, _, conversation, service = env
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    with pytest.raises(FileTooLarge):
        await service.save_upload(
            conversation.id, USER_ID, "big.csv", make_reader(b"x" * (1024 * 1024 + 1))
        )
    assert uow.commits == 0


@pytest.mark.asyncio
async def test_upload_quota(env, monkeypatch):
    _, _, conversation, service = env
    monkeypatch.setattr(settings, "max_files_per_conversation", 1)
    await service.save_upload(conversation.id, USER_ID, "a.csv", make_reader(b"1"))
    with pytest.raises(UploadQuotaExceeded):
        await service.save_upload(conversation.id, USER_ID, "b.csv", make_reader(b"2"))


@pytest.mark.asyncio
async def test_upload_requires_owned_conversation(env):
    _, _, conversation, service = env
    with pytest.raises(ConversationNotFound):
        await service.save_upload(
            conversation.id, uuid.uuid4(), "a.csv", make_reader(b"1")
        )


@pytest.mark.asyncio
async def test_read_owned_checks_ownership_and_existence(env):
    _, storage, conversation, service = env
    row = await service.save_upload(
        conversation.id, USER_ID, "a.csv", make_reader(b"hello")
    )
    record, data = await service.read_owned(row.id, USER_ID)
    assert data == b"hello"
    assert record.filename == "a.csv"

    with pytest.raises(FileNotFound):
        await service.read_owned(row.id, uuid.uuid4())
    with pytest.raises(FileNotFound):
        await service.read_owned(uuid.uuid4(), USER_ID)

    storage.delete_workspace(str(conversation.id))
    with pytest.raises(FileMissing):
        await service.read_owned(row.id, USER_ID)


@pytest.mark.asyncio
async def test_build_outputs_zip(env):
    uow, storage, conversation, service = env
    storage.save_input(str(conversation.id), "x.txt", b"x")
    (storage.workspace_path(str(conversation.id)) / "outputs" / "report.md").write_text(
        "hi", encoding="utf-8"
    )
    from app.application.file_service import reconcile_outputs

    rows = await reconcile_outputs(uow, storage, conversation.id)
    assert [r.path for r in rows] == ["outputs/report.md"]

    data = await service.build_outputs_zip(conversation.id, USER_ID)
    assert data[:2] == b"PK"
