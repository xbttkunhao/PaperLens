"""分析任务端点。

POST   /api/v1/analyze/{pid}        触发分析 → { task_id, status }
GET    /api/v1/analyze/{pid}/status 查询分析状态 → { status, progress, message }
GET    /api/v1/analyze/{pid}/result 获取分析结果 → AnalysisResult
DELETE /api/v1/analyze/{pid}        清理论文与结果 → { deleted: true }
"""

from fastapi import APIRouter

from backend.core.exceptions import AnalysisError
from backend.models.request import AnalysisRequest
from backend.models.response import AnalysisResultResponse, DeleteResponse, StatusResponse, TaskResponse
from backend.services import pdf_service
from backend.services.analysis_service import get_analysis_service
from engine.llm.base import create_provider

router = APIRouter()


@router.post("/analyze/{paper_id}", response_model=TaskResponse)
async def start_analysis(paper_id: str, req: AnalysisRequest) -> TaskResponse:
    """触发论文分析，返回 task_id（等同于 paper_id）。"""
    # 1. 创建 LLM Provider（同步工厂，仅实例化客户端，不发起网络请求）
    try:
        provider = create_provider(req.provider, req.api_key, req.model)
    except ValueError as exc:
        raise AnalysisError(str(exc), code="invalid_api_key", status_code=400) from exc

    # 2. 委托服务层启动后台分析
    svc = get_analysis_service()
    return await svc.start_analysis(paper_id, provider, options=req.options.model_dump())


@router.get("/analyze/{paper_id}/status", response_model=StatusResponse)
async def get_analysis_status(paper_id: str) -> StatusResponse:
    """查询分析任务状态（含进度）。论文不存在 → 404。"""
    return get_analysis_service().get_status(paper_id)


@router.get("/analyze/{paper_id}/result", response_model=AnalysisResultResponse)
async def get_analysis_result(paper_id: str) -> dict:
    """获取完整分析结果。

    未开始 → 404；分析中 → 409；失败 → 500。
    """
    result = get_analysis_service().get_result(paper_id)
    return result.to_dict()


@router.delete("/analyze/{paper_id}", response_model=DeleteResponse)
async def delete_paper(paper_id: str) -> DeleteResponse:
    """清理论文文件与分析结果（幂等）。"""
    svc = get_analysis_service()
    # 先取消后台任务、清理内存，再删磁盘文件（避免任务仍在向已删目录写结果）
    svc.delete_task(paper_id)
    pdf_service.delete_paper_files(paper_id)
    return DeleteResponse(deleted=True)
