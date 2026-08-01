"""API 响应模型（Pydantic）。"""

from typing import Literal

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


# 分析任务状态：pending=已上传未分析 | analyzing=分析中 | complete=完成 | failed=失败
TaskStatus = Literal["pending", "analyzing", "complete", "failed"]


class StatusResponse(BaseModel):
    """分析状态响应。"""

    paper_id: str
    status: TaskStatus = Field(description="pending | analyzing | complete | failed")
    progress: float = Field(default=0.0, ge=0.0, le=1.0)
    message: str = ""


class FormulaExplanationResponse(BaseModel):
    """单个公式解释。"""

    latex: str = ""
    explanation: str = ""
    variables: dict[str, str] = Field(default_factory=dict)


class ExperimentalResultsResponse(BaseModel):
    """实验结果总结。"""

    setup: str = ""
    results: str = ""
    conclusion: str = ""


class SourceRefResponse(BaseModel):
    """原文引用：论断 + 原文原句 + 章节 + 页码。"""

    claim: str = ""
    quote: str = ""
    section: str = ""
    page: int = 0


class AnalysisResultResponse(BaseModel):
    """论文分析结果（与 engine AnalysisResult.to_dict() 结构一致）。"""

    paper_id: str
    summary: str = ""
    summary_evidence: list[SourceRefResponse] = Field(default_factory=list)
    core_contributions: list[str] = Field(default_factory=list)
    contributions_evidence: list[SourceRefResponse] = Field(default_factory=list)
    method_flowchart: str = ""
    formula_explanations: list[FormulaExplanationResponse] = Field(default_factory=list)
    experimental_results: ExperimentalResultsResponse = Field(default_factory=ExperimentalResultsResponse)
    reviewer_questions: list[str] = Field(default_factory=list)
    raw_responses: dict = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    """统一错误响应。"""

    error: str
    detail: str


class DeleteResponse(BaseModel):
    """删除成功响应。"""

    deleted: bool = True
