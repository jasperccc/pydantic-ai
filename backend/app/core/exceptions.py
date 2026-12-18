"""业务错误：错误码、AppError 基类与所有子类。service / repository / storage 都只抛这里的异常。"""

from enum import StrEnum


class ErrorCode(StrEnum):
    VALIDATION_ERROR = "validation_error"
    INTERNAL_ERROR = "internal_error"
    HTTP_ERROR = "http_error"
    CONVERSATION_NOT_FOUND = "conversation_not_found"
    CONVERSATION_BUSY = "conversation_busy"
    FILE_NOT_FOUND = "file_not_found"
    FILE_MISSING = "file_missing"
    INVALID_FILE = "invalid_file"
    INVALID_PATH = "invalid_path"
    RUN_START_FAILED = "run_start_failed"
    LOCAL_USER_MISSING = "local_user_missing"
    BUDGET_EXHAUSTED = "budget_exhausted"


class AppError(Exception):
    """所有业务错误的基类：带 HTTP 状态码、稳定错误码和给用户看的消息。"""

    def __init__(self, code: str, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.code = str(code)
        self.message = message
        self.status_code = status_code


class ConversationNotFound(AppError):
    def __init__(self) -> None:
        super().__init__(ErrorCode.CONVERSATION_NOT_FOUND, "会话不存在", 404)


class ConversationBusy(AppError):
    def __init__(self) -> None:
        super().__init__(ErrorCode.CONVERSATION_BUSY, "这个会话正在运行中，请稍候", 409)


class FileNotFound(AppError):
    def __init__(self) -> None:
        super().__init__(ErrorCode.FILE_NOT_FOUND, "文件不存在", 404)


class FileMissing(AppError):
    def __init__(self) -> None:
        super().__init__(ErrorCode.FILE_MISSING, "文件已不存在", 404)


class InvalidPath(AppError):
    def __init__(self, message: str = "非法文件路径") -> None:
        super().__init__(ErrorCode.INVALID_PATH, message, 400)


class InvalidFile(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(ErrorCode.INVALID_FILE, message, 400)


class UnsupportedFileType(InvalidFile):
    pass


class FileTooLarge(InvalidFile):
    pass


class UploadQuotaExceeded(InvalidFile):
    pass


class RunStartFailed(AppError):
    def __init__(self) -> None:
        super().__init__(ErrorCode.RUN_START_FAILED, "启动运行失败，请重试", 500)


class LocalUserMissing(AppError):
    def __init__(self) -> None:
        super().__init__(
            ErrorCode.LOCAL_USER_MISSING, "本地用户不存在，请先运行数据库迁移", 500
        )


class BudgetExhausted(AppError):
    def __init__(self, budget_usd: float, remaining_usd: float) -> None:
        super().__init__(
            ErrorCode.BUDGET_EXHAUSTED,
            f"今日预算不足（上限 ${budget_usd:.2f}，剩余 ${remaining_usd:.3f}），"
            "请明天再试或调高 DAILY_BUDGET_USD",
            429,
        )
