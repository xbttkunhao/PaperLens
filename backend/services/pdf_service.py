"""PDF 文件服务：文件验证、保存、解析、删除。

只做文件 I/O 与解析委托，不管理任务状态（任务状态在 analysis_service 中）。

文件布局：
- data/uploads/{paper_id}.pdf        原始上传 PDF
- data/outputs/{paper_id}/parsed.json ParsedDocument 序列化（调试 / 复用）
- data/outputs/{paper_id}/result.json AnalysisResult 序列化（由 analysis_service 写入）
"""

from __future__ import annotations

import asyncio
import json
import re
import shutil
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import UploadFile

from backend.core.config import get_settings
from backend.core.exceptions import FileTooLargeError, UnsupportedFileError
from engine.pdf_parser.extractor import parse_pdf, ParsedDocument


def generate_paper_id() -> str:
    """生成唯一 paper_id：时间戳 + 8 位 uuid hex。"""
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{ts}_{uuid.uuid4().hex[:8]}"


def _sanitize_filename(filename: str) -> str:
    """清理文件名，去除路径分隔符等危险字符。"""
    cleaned = re.sub(r"[^\w\-. ]", "_", filename or "").strip()
    return cleaned or "unnamed.pdf"


def _check_pdf_magic(content: bytes) -> bool:
    """检查文件头是否为 PDF 魔数（%PDF-）。"""
    return len(content) >= 4 and content[:4] == b"%PDF"


def validate_upload(file: UploadFile) -> None:
    """验证上传文件的合法性，不合法时抛出对应异常。

    检查项（依次）：
    1. 扩展名必须是 .pdf
    2. Content-Type 含 pdf（缺失时跳过，宽容处理）
    3. 文件头魔数 %PDF-
    4. 文件大小（优先用 Content-Length header；磁盘二次校验在 save_and_parse 中）
    """
    settings = get_settings()
    filename = file.filename or ""
    suffix = Path(filename).suffix.lower()

    if suffix not in settings.allowed_extensions:
        raise UnsupportedFileError(
            f"不支持的文件格式 '{suffix or '无扩展名'}'，仅支持 {settings.allowed_extensions}"
        )

    content_type = (file.content_type or "").lower()
    if content_type and "pdf" not in content_type:
        raise UnsupportedFileError(f"文件 Content-Type 不是 application/pdf：{content_type}")

    # 读取前 4 字节校验魔数后 seek 回原位，保证后续 read() 能读到完整内容
    header = file.file.read(4)
    file.file.seek(0)
    if not _check_pdf_magic(header):
        raise UnsupportedFileError("文件内容不是有效的 PDF 格式")

    content_length = file.headers.get("content-length")
    if content_length:
        max_bytes = settings.max_file_size_mb * 1024 * 1024
        if int(content_length) > max_bytes:
            raise FileTooLargeError(
                f"文件大小超过限制 {settings.max_file_size_mb}MB"
            )


async def save_and_parse(file: UploadFile, paper_id: str | None = None) -> tuple[ParsedDocument, str]:
    """保存 PDF 到磁盘并解析（CPU 密集的 parse_pdf 在线程池中执行）。

    Args:
        file: 上传文件。
        paper_id: 可指定 paper_id（测试用），缺省自动生成。

    Returns:
        (ParsedDocument, 清理后的原始文件名)。

    Raises:
        FileTooLargeError: 磁盘真实大小超限（保存后校验）。
    """
    settings = get_settings()
    pid = paper_id or generate_paper_id()

    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    settings.output_dir.mkdir(parents=True, exist_ok=True)

    # 1. 保存文件
    safe_name = _sanitize_filename(file.filename or "uploaded.pdf")
    pdf_path = settings.upload_dir / f"{pid}.pdf"
    content = await file.read()
    pdf_path.write_bytes(content)

    # 2. 二次大小检查（以磁盘真实大小为准）
    max_bytes = settings.max_file_size_mb * 1024 * 1024
    actual_size = pdf_path.stat().st_size
    if actual_size > max_bytes:
        pdf_path.unlink(missing_ok=True)
        raise FileTooLargeError(
            f"文件大小 {actual_size / (1024 * 1024):.1f}MB 超过限制 {settings.max_file_size_mb}MB"
        )

    # 3. CPU 密集解析：放入默认线程池，避免阻塞事件循环
    loop = asyncio.get_running_loop()
    try:
        parsed = await loop.run_in_executor(None, parse_pdf, str(pdf_path), pid)
    except Exception:
        pdf_path.unlink(missing_ok=True)
        raise

    # 4. 持久化解析结果
    output_dir = settings.output_dir / pid
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "parsed.json").write_text(
        json.dumps(parsed.to_dict(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return parsed, safe_name


def delete_paper_files(paper_id: str) -> None:
    """删除论文相关磁盘文件（上传 PDF + 输出目录）。"""
    settings = get_settings()
    (settings.upload_dir / f"{paper_id}.pdf").unlink(missing_ok=True)
    output_dir = settings.output_dir / paper_id
    if output_dir.exists():
        shutil.rmtree(output_dir, ignore_errors=True)
