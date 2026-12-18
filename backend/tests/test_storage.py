import uuid

from app.storage.local import LocalStorage


def test_list_outputs_skips_hidden_and_python_cache(tmp_path):
    storage = LocalStorage(tmp_path)
    cid = str(uuid.uuid4())
    storage.ensure_workspace(cid)
    outputs = tmp_path / cid / "outputs"
    (outputs / "report.md").write_text("# report", encoding="utf-8")
    (outputs / ".hidden").write_text("x", encoding="utf-8")
    (outputs / "__pycache__").mkdir()
    (outputs / "__pycache__" / "tool.cpython-313.pyc").write_bytes(b"pyc")
    (outputs / "tool.pyc").write_bytes(b"pyc")

    listed = storage.list_outputs(cid)

    assert [item.path for item in listed] == ["outputs/report.md"]


def test_ensure_workspace_grants_sandbox_write_access(tmp_path):
    storage = LocalStorage(tmp_path)
    cid = str(uuid.uuid4())

    storage.ensure_workspace(cid)

    workspace = tmp_path / cid
    # 沙箱容器以非 root 用户运行：根目录与 outputs/ 可写，inputs/ 只读
    assert (workspace.stat().st_mode & 0o777) == 0o777
    assert ((workspace / "outputs").stat().st_mode & 0o777) == 0o777
    assert ((workspace / "inputs").stat().st_mode & 0o777) == 0o755
