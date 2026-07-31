"""PDF 上传端点。

POST /api/v1/upload
- 接受 PDF 文件
- 验证文件（大小、MIME 类型、PDF 头）
- 保存到 data/uploads/
- 返回 paper_id
"""

from fastapi import APIRouter, UploadFile, File

router = APIRouter()


@router.post("/upload")
async def upload_pdf(file: UploadFile = File(...)) -> dict:
    """上传论文 PDF，返回 paper_id。"""
    # TODO(Phase 4): 实现文件验证、保存、生成 paper_id
    raise NotImplementedError("Phase 4 实现")
