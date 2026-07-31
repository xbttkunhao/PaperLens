"""engine.pdf_parser - PDF 解析模块。

公开 API：
    parse_pdf(file_path: str | Path) -> ParsedDocument
"""

from engine.pdf_parser.extractor import parse_pdf, ParsedDocument

__all__ = ["parse_pdf", "ParsedDocument"]
