"""公式检测与提取。

负责：
- 利用 marker 内置 Nougat 进行公式 -> LaTeX 转换
- LaTeX 后处理（清理格式、规范化符号）
- 公式分类（inline vs display，编号 vs 无编号）
- 关联公式与上下文段落
"""

from __future__ import annotations

from engine.pdf_parser.extractor import ParsedDocument


def extract_formulas(parsed: ParsedDocument) -> ParsedDocument:
    """提取并整理论文中的公式。

    TODO(Phase 2): 完整实现。
    """
    raise NotImplementedError("Phase 2 实现")
