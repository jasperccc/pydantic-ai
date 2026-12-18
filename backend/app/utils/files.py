import mimetypes
from pathlib import Path

from app.core.exceptions import UnsupportedFileType

ALLOWED_EXTENSIONS = {".pdf", ".csv", ".xlsx", ".txt", ".md", ".png", ".jpg", ".jpeg"}
MAX_OUTPUT_BYTES = 100 * 1024 * 1024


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
