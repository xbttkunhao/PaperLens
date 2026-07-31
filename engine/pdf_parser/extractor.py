"""PDF 核心文本提取（pymupdf）。

负责：
- 按页提取原始文本
- 提取块级结构化文本（保留字体大小与位置，用于标题检测）
- 提取嵌入图片并保存到 data/outputs/{paper_id}/figures/
- 提取 PDF 元数据（标题、作者）

注意：marker 的导入使用 lazy import，避免未安装时阻塞应用启动。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class Section:
    """论文章节。"""

    heading: str
    level: int = 1
    content: str = ""
    page_start: int = 0
    page_end: int = 0


@dataclass
class Formula:
    """公式（LaTeX 形式）。"""

    latex: str
    kind: str = "display"  # "inline" | "display"
    number: str | None = None
    context: str = ""  # 公式所在段落上下文


@dataclass
class Figure:
    """图。"""

    caption: str = ""
    path: str = ""
    page: int = 0


@dataclass
class Table:
    """表格。"""

    caption: str = ""
    content: str = ""
    page: int = 0


@dataclass
class TextChunk:
    """LLM 输入分块。"""

    text: str
    section: str = ""
    page_start: int = 0
    page_end: int = 0
    token_count: int = 0


@dataclass
class ParsedDocument:
    """论文解析结果。"""

    paper_id: str
    title: str = ""
    authors: list[str] = field(default_factory=list)
    abstract: str = ""
    sections: list[Section] = field(default_factory=list)
    formulas: list[Formula] = field(default_factory=list)
    figures: list[Figure] = field(default_factory=list)
    tables: list[Table] = field(default_factory=list)
    full_text: str = ""
    chunks: list[TextChunk] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        """序列化为可 JSON 序列化的字典。"""
        return {
            "paper_id": self.paper_id,
            "title": self.title,
            "authors": self.authors,
            "abstract": self.abstract,
            "sections": [
                {
                    "heading": s.heading,
                    "level": s.level,
                    "content": s.content,
                    "page_start": s.page_start,
                    "page_end": s.page_end,
                }
                for s in self.sections
            ],
            "formulas": [
                {"latex": f.latex, "kind": f.kind, "number": f.number, "context": f.context}
                for f in self.formulas
            ],
            "figures": [{"caption": f.caption, "path": f.path, "page": f.page} for f in self.figures],
            "tables": [{"caption": t.caption, "content": t.content, "page": t.page} for t in self.tables],
            "full_text": self.full_text,
            "chunks": [
                {
                    "text": c.text,
                    "section": c.section,
                    "page_start": c.page_start,
                    "page_end": c.page_end,
                    "token_count": c.token_count,
                }
                for c in self.chunks
            ],
            "metadata": self.metadata,
        }


def parse_pdf(file_path: str | Path, paper_id: str | None = None) -> ParsedDocument:
    """解析 PDF 文件为 ParsedDocument。

    TODO(Phase 2): 完整实现：
    - pymupdf 文本/结构/图片提取
    - marker 公式与结构解析（lazy import）
    - 分块处理
    """
    raise NotImplementedError("Phase 2 实现")
