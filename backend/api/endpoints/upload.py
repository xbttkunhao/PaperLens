"""PDF 上传端点。

POST /api/v1/upload
- 接受 PDF 文件
- 验证文件（大小、MIME 类型、PDF 头）
- 保存到 data/uploads/
- 解析 PDF（CPU 密集，在线程池执行）
- 缓存解析结果供分析阶段使用
- 返回 paper_id、filename、pages
"""

from fastapi import APIRouter, File, UploadFile

from backend.models.response import UploadResponse
from backend.services import pdf_service
from backend.services.analysis_service import get_analysis_service

router = APIRouter()


@router.post("/upload", response_model=UploadResponse)
async def upload_pdf(file: UploadFile = File(...)) -> UploadResponse:
    """上传论文 PDF，返回 paper_id、文件名、页数。"""
    # 1. 验证文件（大小 / 扩展名 / MIME / PDF 魔数）
    pdf_service.validate_upload(file)

    # 2. 保存 + 解析（CPU 解析在线程池中运行）
    parsed, original_filename = await pdf_service.save_and_parse(file)

    # 3. 缓存解析结果，供后续分析阶段使用
    get_analysis_service().cache_parsed(parsed.paper_id, parsed)

    # 4. 返回响应
    pages = int(parsed.metadata.get("pages", 0)) if parsed.metadata else 0
    return UploadResponse(
        paper_id=parsed.paper_id,
        filename=original_filename,
        pages=pages,
    )
