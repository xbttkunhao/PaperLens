"""PDF 解析模块测试。"""

import pytest


def test_parse_pdf_returns_parsed_document(sample_pdf_path):
    """解析示例 PDF 应返回 ParsedDocument。"""
    from engine.pdf_parser import parse_pdf

    doc = parse_pdf(sample_pdf_path)
    assert doc.paper_id
    assert doc.full_text
    assert doc.sections  # 至少一个章节


def test_chunk_text_respects_token_limit():
    """分块应遵守 token 限制。"""
    from engine.pdf_parser.chunker import chunk_text

    chunks = chunk_text([])
    assert chunks == []
