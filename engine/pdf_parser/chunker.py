"""文本分块模块。

负责：
- 按章节 / 段落边界智能分割文本
- 遵守 token 限制（不同模型可配置：DeepSeek 8K、Claude 200K）
- 保留公式与上下文段落跨块关联
- 生成块元数据（章节名、页码范围、token 数）
"""

from __future__ import annotations

from engine.pdf_parser.extractor import ParsedDocument, TextChunk


def chunk_text(parsed: ParsedDocument, max_tokens: int = 8000) -> list[TextChunk]:
    """将论文文本切分为 LLM 可处理的分块。

    TODO(Phase 2): 完整实现。
    """
    raise NotImplementedError("Phase 2 实现")
