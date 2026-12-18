"""短时效下载链接签名：HMAC-SHA256(file_id + 过期时间)。"""

from __future__ import annotations

import hashlib
import hmac
from datetime import UTC, datetime


def sign_download(file_id: str, expires: int, secret: str) -> str:
    message = f"{file_id}:{expires}".encode()
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def verify_download(
    file_id: str,
    expires: int,
    signature: str,
    secret: str,
    now: datetime | None = None,
) -> bool:
    now = now or datetime.now(UTC)
    if expires < int(now.timestamp()):
        return False
    expected = sign_download(file_id, expires, secret)
    return hmac.compare_digest(expected, signature)
