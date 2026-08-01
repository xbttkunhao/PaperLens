"""自定义异常体系。

后端各层抛出的业务异常，由全局异常处理器统一转换为 HTTP 响应。
"""


class AppError(Exception):
    """业务异常基类。"""

    status_code: int = 500
    code: str = "internal_error"

    def __init__(self, message: str, *, code: str | None = None, status_code: int | None = None):
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code


class FileTooLargeError(AppError):
    """上传文件超出大小限制。"""

    def __init__(self, message: str = "文件超出大小限制"):
        super().__init__(message, code="file_too_large", status_code=413)


class UnsupportedFileError(AppError):
    """不支持的文件格式。"""

    def __init__(self, message: str = "不支持的文件格式，仅支持 PDF"):
        super().__init__(message, code="unsupported_file", status_code=415)


class PaperNotFoundError(AppError):
    """论文不存在。"""

    def __init__(self, message: str = "论文不存在"):
        super().__init__(message, code="paper_not_found", status_code=404)


class AnalysisError(AppError):
    """分析过程出错。"""

    def __init__(
        self,
        message: str = "分析过程出错",
        *,
        code: str | None = None,
        status_code: int | None = None,
    ):
        # 缺省时使用类属性默认值（analysis_error / 500）
        super().__init__(message, code=code, status_code=status_code)


class InvalidAPIKeyError(AppError):
    """API Key 无效或缺失。"""

    def __init__(self, message: str = "API Key 无效或缺失"):
        super().__init__(message, code="invalid_api_key", status_code=401)
