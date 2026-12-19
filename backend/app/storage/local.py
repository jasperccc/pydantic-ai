import hashlib
import io
import re
import shutil
import zipfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from app.core.exceptions import FileMissing, InvalidPath
from app.utils.files import MAX_OUTPUT_BYTES

_ID_RE = re.compile(r"^[0-9a-fA-F-]{36}$")
# 不算交付产物的目录/后缀：隐藏文件、Python 字节码缓存等
_IGNORED_DIRS = frozenset({"__pycache__"})
_IGNORED_SUFFIXES = frozenset({".pyc", ".pyo"})


@dataclass(frozen=True)
class StoredOutput:
    """存储层扫描到的产物文件元数据。"""

    path: str  # 相对工作区路径，如 outputs/report.md
    filename: str
    size_bytes: int
    sha256: str


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class LocalStorage:
    """本地目录实现的工作区存储：每个会话一个目录，下面 inputs/ 与 outputs/。"""

    def __init__(self, root: Path) -> None:
        self._root = root

    def _conversation_dir(self, conversation_id: str) -> Path:
        if not _ID_RE.match(conversation_id):
            raise InvalidPath("非法的会话 ID")
        return self._root / conversation_id

    def ensure_workspace(self, conversation_id: str) -> None:
        root = self._conversation_dir(conversation_id)
        inputs = root / "inputs"
        outputs = root / "outputs"
        inputs.mkdir(parents=True, exist_ok=True)
        outputs.mkdir(parents=True, exist_ok=True)
        # 沙箱容器以非 root 用户（uid 1000）运行：工作区根目录和 outputs/ 需要可写，inputs/ 只读
        root.chmod(0o777)
        outputs.chmod(0o777)
        inputs.chmod(0o755)

    def workspace_path(self, conversation_id: str) -> Path:
        return self._conversation_dir(conversation_id)

    def delete_workspace(self, conversation_id: str) -> None:
        root = self._conversation_dir(conversation_id)
        if root.exists():
            shutil.rmtree(root, ignore_errors=True)

    def save_input(self, conversation_id: str, filename: str, data: bytes) -> None:
        self.ensure_workspace(conversation_id)
        target = self._conversation_dir(conversation_id) / "inputs" / filename
        target.write_bytes(data)

    def input_exists(self, conversation_id: str, filename: str) -> bool:
        return (self._conversation_dir(conversation_id) / "inputs" / filename).exists()

    def delete_input(self, conversation_id: str, rel_path: str) -> None:
        """删除 inputs/ 下的一个文件；越界路径直接拒绝，文件不存在时静默返回。"""
        root = self._conversation_dir(conversation_id).resolve()
        inputs = (root / "inputs").resolve()
        target = (root / rel_path).resolve()
        if not target.is_relative_to(inputs):
            raise InvalidPath()
        target.unlink(missing_ok=True)

    def list_outputs(self, conversation_id: str) -> list[StoredOutput]:
        """递归扫描 outputs/，忽略隐藏文件、缓存目录和超过单文件上限的产物。"""
        root = self._conversation_dir(conversation_id)
        outputs = root / "outputs"
        if not outputs.exists():
            return []
        results: list[StoredOutput] = []
        for path in sorted(outputs.rglob("*")):
            if not path.is_file():
                continue
            rel_parts = path.relative_to(root).parts
            if any(part.startswith(".") or part in _IGNORED_DIRS for part in rel_parts):
                continue
            if path.suffix.lower() in _IGNORED_SUFFIXES:
                continue
            size = path.stat().st_size
            if size > MAX_OUTPUT_BYTES:
                continue
            results.append(
                StoredOutput(
                    path=path.relative_to(root).as_posix(),
                    filename=path.name,
                    size_bytes=size,
                    sha256=_sha256_file(path),
                )
            )
        return results

    def read(self, conversation_id: str, rel_path: str) -> bytes:
        root = self._conversation_dir(conversation_id).resolve()
        target = (root / rel_path).resolve()
        if not target.is_relative_to(root):
            raise InvalidPath()
        if not target.is_file():
            raise FileMissing()
        return target.read_bytes()

    def build_zip(
        self, conversation_id: str, items: Sequence[tuple[str, str]]
    ) -> bytes:
        buf = io.BytesIO()
        used: set[str] = set()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for rel_path, filename in items:
                try:
                    data = self.read(conversation_id, rel_path)
                except (InvalidPath, FileMissing):
                    continue
                name = filename
                stem, suffix = Path(filename).stem, Path(filename).suffix
                n = 2
                while name in used:
                    name = f"{stem}-{n}{suffix}"
                    n += 1
                used.add(name)
                zf.writestr(name, data)
        return buf.getvalue()
