import re
import shutil
from pathlib import Path

from app.config import settings

_ID_RE = re.compile(r"^[0-9a-fA-F-]{36}$")


def _conversation_dir(conversation_id: str) -> Path:
    if not _ID_RE.match(conversation_id):
        raise ValueError("invalid conversation id")
    return settings.workspace_root / conversation_id


def ensure_workspace(conversation_id: str) -> Path:
    root = _conversation_dir(conversation_id)
    (root / "inputs").mkdir(parents=True, exist_ok=True)
    (root / "outputs").mkdir(parents=True, exist_ok=True)
    return root


def delete_workspace(conversation_id: str) -> None:
    root = _conversation_dir(conversation_id)
    if root.exists():
        shutil.rmtree(root, ignore_errors=True)


def safe_resolve(conversation_id: str, rel_path: str) -> Path:
    """把 workspace 内的相对路径解析成绝对路径，越界（../）直接报错。"""
    root = ensure_workspace(conversation_id).resolve()
    target = (root / rel_path).resolve()
    if not target.is_relative_to(root):
        raise ValueError("path escapes workspace")
    return target
