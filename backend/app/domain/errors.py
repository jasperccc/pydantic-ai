from app.core.errors import AppError, ErrorCode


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
