import uuid

import pytest

from app.config import settings
from app.services import workspace_service
from app.services.file_service import guess_mime, sanitize_filename


@pytest.fixture
def workspace_tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "workspace_root", tmp_path)
    return tmp_path


def test_workspace_created_with_inputs_and_outputs(workspace_tmp):
    cid = str(uuid.uuid4())
    root = workspace_service.ensure_workspace(cid)
    assert (root / "inputs").is_dir()
    assert (root / "outputs").is_dir()
    assert root.parent == workspace_tmp


def test_workspace_rejects_bad_conversation_id(workspace_tmp):
    with pytest.raises(ValueError):
        workspace_service.ensure_workspace("../../etc")


def test_safe_resolve_blocks_traversal(workspace_tmp):
    cid = str(uuid.uuid4())
    ok = workspace_service.safe_resolve(cid, "outputs/report.md")
    assert ok.name == "report.md"
    with pytest.raises(ValueError):
        workspace_service.safe_resolve(cid, "../../etc/passwd")


def test_delete_workspace(workspace_tmp):
    cid = str(uuid.uuid4())
    root = workspace_service.ensure_workspace(cid)
    (root / "outputs" / "a.txt").write_text("x", encoding="utf-8")
    workspace_service.delete_workspace(cid)
    assert not root.exists()
    # 再删一次不应报错
    workspace_service.delete_workspace(cid)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("report.md", "report.md"),
        ("../../etc/passwd", "passwd"),
        ("a<b>:c?.txt", "a_b_c_.txt"),
        ("  .hidden ", "hidden"),
        ("", "file"),
        ("x" * 200 + ".csv", "x" * 76 + ".csv"),
    ],
)
def test_sanitize_filename(raw, expected):
    assert sanitize_filename(raw) == expected


def test_guess_mime():
    assert guess_mime("a.md").startswith("text/markdown")
    assert guess_mime("a.csv").startswith("text/plain")
    assert guess_mime("a.bin") == "application/octet-stream"
