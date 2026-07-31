"""API 响应模型（Pydantic）。"""

from pydantic import BaseModel, Field


class UploadResponse(BaseModel):
    """上传成功的响应。"""

    paper_id: str
    filename: str
    pages: int = 0


class TaskResponse(BaseModel):
    """任务创建成功的响应。"""

    task_id: str
    paper_id: str
    status: str


class StatusResponse(BaseModel):
    """分析状态响应。"""

    paper_id: str
    status: str = Field(description="pending | parsing | analyzing | complete | failed")
    progress: float = Field(default=0.0, ge=0.0, le=1.0)
    message: str = ""


class DeleteResponse(BaseModel):
    """删除成功响应。"""

    deleted: bool = True
