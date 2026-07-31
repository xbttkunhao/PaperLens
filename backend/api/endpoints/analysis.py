"""分析任务端点。

POST   /api/v1/analyze/{pid}        -> 触发分析
GET    /api/v1/analyze/{pid}/status  -> 查询分析状态
GET    /api/v1/analyze/{pid}/result  -> 获取分析结果
DELETE /api/v1/analyze/{pid}        -> 清理论文与结果
"""

from fastapi import APIRouter

router = APIRouter()


@router.post("/analyze/{paper_id}")
async def start_analysis(paper_id: str) -> dict:
    """触发论文分析，返回 task_id。"""
    # TODO(Phase 4): 实现分析任务触发
    raise NotImplementedError("Phase 4 实现")


@router.get("/analyze/{paper_id}/status")
async def get_analysis_status(paper_id: str) -> dict:
    """查询分析任务状态。"""
    # TODO(Phase 4): 实现状态查询
    raise NotImplementedError("Phase 4 实现")


@router.get("/analyze/{paper_id}/result")
async def get_analysis_result(paper_id: str) -> dict:
    """获取完整分析结果。"""
    # TODO(Phase 4): 实现结果获取
    raise NotImplementedError("Phase 4 实现")


@router.delete("/analyze/{paper_id}")
async def delete_paper(paper_id: str) -> dict:
    """清理论文文件与分析结果。"""
    # TODO(Phase 4): 实现资源清理
    raise NotImplementedError("Phase 4 实现")
