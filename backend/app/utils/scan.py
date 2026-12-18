"""上传文本文件的内容扫描：检测提示注入、凭证外泄指令与不可见字符。"""

from __future__ import annotations

from pathlib import Path

from pydantic_ai_harness.artifact_scanning import ArtifactScanner

SCANNED_EXTENSIONS = {".txt", ".md", ".csv"}

_SCANNER = ArtifactScanner(
    threats=["injection", "role_override", "exfiltration", "invisible_unicode"]
)


def scan_text_upload(filename: str, data: bytes) -> str | None:
    """扫描文本类上传文件；有风险时返回威胁摘要，否则返回 None。"""
    if Path(filename).suffix.lower() not in SCANNED_EXTENSIONS:
        return None
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None
    result = _SCANNER.scan(text, source=filename)
    if not result.flagged:
        return None
    return result.summary()
