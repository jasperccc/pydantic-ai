DEFAULT_TITLE = "新会话"
MAX_TITLE_LENGTH = 20


def derive_title(prompt: str) -> str | None:
    """用首条用户消息的前 20 个字符作为会话标题；空消息返回 None。"""
    clean = " ".join(prompt.split())
    if not clean:
        return None
    return clean[:MAX_TITLE_LENGTH]
