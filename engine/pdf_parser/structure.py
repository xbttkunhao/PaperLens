"""PDF 结构化解析（marker）。

负责：
- 使用 marker 将 PDF 页转换为 Markdown
- 检测章节（Abstract / Introduction / Methods / Results 等）
- 提取图表标题
- 处理学术论文多栏布局

注意：marker 依赖 PyTorch，使用 lazy import。
"""

from __future__ import annotations

from engine.pdf_parser.extractor import ParsedDocument


def parse_structure(file_path: str, parsed: ParsedDocument) -> ParsedDocument:
    """使用 marker 解析 PDF 结构，更新 ParsedDocument。

    TODO(Phase 2): 完整实现。
    """
    raise NotImplementedError("Phase 2 实现")
