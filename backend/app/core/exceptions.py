"""业务错误：错误码、AppError 基类与所有子类。service / repository / storage 都只抛这里的异常。"""

from enum import StrEnum


class ErrorCode(StrEnum):
    VALIDATION_ERROR = "validation_error"
    INTERNAL_ERROR = "internal_error"
    HTTP_ERROR = "http_error"
    UNAUTHENTICATED = "unauthenticated"
    INVALID_CREDENTIALS = "invalid_credentials"
    EMAIL_TAKEN = "email_taken"
    ACCOUNT_DISABLED = "account_disabled"
    CONVERSATION_NOT_FOUND = "conversation_not_found"
    CONVERSATION_BUSY = "conversation_busy"
    CONCURRENCY_LIMIT = "concurrency_limit"
    UNSUPPORTED_MODEL = "unsupported_model"
    APPROVAL_NOT_FOUND = "approval_not_found"
    FILE_NOT_FOUND = "file_not_found"
    FILE_MISSING = "file_missing"
    DOWNLOAD_LINK_INVALID = "download_link_invalid"
    INVALID_FILE = "invalid_file"
    INVALID_PATH = "invalid_path"
    RUN_START_FAILED = "run_start_failed"
    BUDGET_EXHAUSTED = "budget_exhausted"
    CHECKPOINT_NOT_FOUND = "checkpoint_not_found"
    QUESTION_NOT_FOUND = "question_not_found"
    FORBIDDEN = "forbidden"
    PROJECT_NOT_FOUND = "project_not_found"
    PROJECT_ARCHIVED = "project_archived"
    PROJECT_DELETE_UNCONFIRMED = "project_delete_unconfirmed"
    PROJECT_BUSY = "project_busy"


class AppError(Exception):
    """所有业务错误的基类：带 HTTP 状态码、稳定错误码和给用户看的消息。"""

    def __init__(self, code: str, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.code = str(code)
        self.message = message
        self.status_code = status_code


class Unauthenticated(AppError):
    def __init__(self) -> None:
        super().__init__(ErrorCode.UNAUTHENTICATED, "请先登录", 401)


class InvalidCredentials(AppError):
    def __init__(self) -> None:
        super().__init__(ErrorCode.INVALID_CREDENTIALS, "邮箱或密码不正确", 401)


class EmailTaken(AppError):
    def __init__(self) -> None:
        super().__init__(ErrorCode.EMAIL_TAKEN, "这个邮箱已经注册过了", 409)


class AccountDisabled(AppError):
    def __init__(self) -> None:
        super().__init__(ErrorCode.ACCOUNT_DISABLED, "账号已停用，请联系管理员", 403)


class InvalidAuthInput(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(ErrorCode.VALIDATION_ERROR, message, 400)


class ConversationNotFound(AppError):
    def __init__(self) -> None:
        super().__init__(ErrorCode.CONVERSATION_NOT_FOUND, "会话不存在", 404)


class ConversationBusy(AppError):
    def __init__(self) -> None:
        super().__init__(ErrorCode.CONVERSATION_BUSY, "这个会话正在运行中，请稍候", 409)


class ConcurrencyLimitExceeded(AppError):
    def __init__(self, limit: int, queue_limit: int = 0) -> None:
        extra = f"，排队也满了（{queue_limit} 个）" if queue_limit else ""
        super().__init__(
            ErrorCode.CONCURRENCY_LIMIT,
            f"同时运行的会话已达上限（{limit} 个）{extra}，请等待其中一个完成后再试",
            429,
        )


class UnsupportedModel(AppError):
    def __init__(self, model: str, available: list[str]) -> None:
        super().__init__(
            ErrorCode.UNSUPPORTED_MODEL,
            f"不支持的模型 {model}，可选：{', '.join(available)}",
            400,
        )


class ApprovalNotFound(AppError):
    def __init__(self) -> None:
        super().__init__(ErrorCode.APPROVAL_NOT_FOUND, "这条审批已处理或不存在", 404)


class FileNotFound(AppError):
    def __init__(self) -> None:
        super().__init__(ErrorCode.FILE_NOT_FOUND, "文件不存在", 404)


class FileMissing(AppError):
    def __init__(self) -> None:
        super().__init__(ErrorCode.FILE_MISSING, "文件已不存在", 404)


class DownloadLinkInvalid(AppError):
    def __init__(self) -> None:
        super().__init__(
            ErrorCode.DOWNLOAD_LINK_INVALID, "下载链接无效或已过期，请重新获取", 403
        )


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


class BudgetExhausted(AppError):
    def __init__(self, budget_usd: float, remaining_usd: float) -> None:
        super().__init__(
            ErrorCode.BUDGET_EXHAUSTED,
            f"今日预算不足（上限 ${budget_usd:.2f}，剩余 ${remaining_usd:.3f}），"
            "请明天再试或调高 DAILY_BUDGET_USD",
            429,
        )


class CheckpointNotFound(AppError):
    def __init__(self) -> None:
        super().__init__(
            ErrorCode.CHECKPOINT_NOT_FOUND,
            "这个任务还没有可用的检查点（可能尚未完成任何一步）",
            404,
        )


class QuestionNotFound(AppError):
    def __init__(self) -> None:
        super().__init__(ErrorCode.QUESTION_NOT_FOUND, "这个问题已经失效或已回答", 409)


class Forbidden(AppError):
    def __init__(self, message: str = "没有权限执行这个操作") -> None:
        super().__init__(ErrorCode.FORBIDDEN, message, 403)


class ProjectNotFound(AppError):
    def __init__(self) -> None:
        super().__init__(ErrorCode.PROJECT_NOT_FOUND, "项目不存在", 404)
