import mimetypes
from pathlib import Path

from app.core.exceptions import InvalidFile, UnsupportedFileType

ALLOWED_EXTENSIONS = {".pdf", ".csv", ".xlsx", ".txt", ".md", ".png", ".jpg", ".jpeg"}
MAX_OUTPUT_BYTES = 100 * 1024 * 1024

_MAGIC_PREFIXES: dict[str, tuple[bytes, ...]] = {
    ".pdf": (b"%PDF-",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".xlsx": (b"PK\x03\x04",),
}


def guess_mime(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext == ".md":
        return "text/markdown; charset=utf-8"
    if ext in {".csv", ".txt"}:
        return "text/plain; charset=utf-8"
    mime, _ = mimetypes.guess_type(filename)
    return mime or "application/octet-stream"


def ensure_allowed(filename: str) -> None:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        allowed = " ".join(sorted(ALLOWED_EXTENSIONS))
        raise UnsupportedFileType(
            f"不支持的文件类型 {ext or '(无后缀)'}，支持：{allowed}"
        )


def ensure_content_matches(filename: str, data: bytes) -> None:
    """按扩展名校验二进制文件头，防止改后缀伪装成允许的类型。"""
    ext = Path(filename).suffix.lower()
    prefixes = _MAGIC_PREFIXES.get(ext)
    if prefixes is None:
        return
    if not any(data.startswith(prefix) for prefix in prefixes):
        raise InvalidFile(f"文件内容与扩展名 {ext} 不匹配")
