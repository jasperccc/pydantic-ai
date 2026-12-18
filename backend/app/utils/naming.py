import re
from collections.abc import Callable
from pathlib import Path

_UNSAFE_CHARS = re.compile(r'[\x00-\x1f<>:"/\\|?*]+')
_MAX_LENGTH = 80


def sanitize_filename(name: str) -> str:
    """只保留文件名本身，去掉路径分隔符和非法字符，超长时保留后缀截断。"""
    base = Path(name or "file").name
    base = _UNSAFE_CHARS.sub("_", base).strip(" .")
    if not base:
        base = "file"
    if len(base) > _MAX_LENGTH:
        ext = Path(base).suffix[:10]
        base = base[: _MAX_LENGTH - len(ext)] + ext
    return base


def next_unique_name(original: str, exists: Callable[[str], bool]) -> str:
    """文件名已存在时依次尝试 name-2.ext、name-3.ext……"""
    if not exists(original):
        return original
    stem, suffix = Path(original).stem, Path(original).suffix
    n = 2
    while exists(f"{stem}-{n}{suffix}"):
        n += 1
    return f"{stem}-{n}{suffix}"
