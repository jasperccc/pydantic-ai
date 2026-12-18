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
