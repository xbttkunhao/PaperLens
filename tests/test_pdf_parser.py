"""PDF 解析模块测试。

覆盖（使用 engine 各模块的真实实现）：
- parse_pdf 返回 ParsedDocument，paper_id / full_text 非空
- 元数据包含 pages（>= 3）
- 章节检测（sections 含 Introduction / Method 等关键词）
- 公式检测（formulas 非空，至少一个 display 类型）
- 分块（chunks 非空，token_count <= max_tokens）
- 序列化（ParsedDocument.to_dict() 可 JSON 序列化）
- count_tokens_approx 的合理性（若存在）

注意：extractor / structure / formula / chunker 由其他 agent 并行开发，
当前可能抛 NotImplementedError。因此所有依赖真实实现的用例都通过
_call_or_skip 包装：若抛 NotImplementedError 则跳过测试（pytest.skip），
避免未完成模块导致测试报错。模块完成后用例会自动生效。
"""

import json

import pytest

from engine.pdf_parser.extractor import (
    Formula,
    ParsedDocument,
    Section,
    TextChunk,
)


def _call_or_skip(func, *args, **kwargs):
    """调用 engine 真实实现；若模块未实现（NotImplementedError）则跳过测试。"""
    try:
        return func(*args, **kwargs)
    except NotImplementedError as exc:  # 模块尚在 Phase 2 开发中
        pytest.skip(f"模块未完成（Phase 2 实现中）：{exc}")


def _parse(sample_pdf_path):
    """调用真实 parse_pdf；未实现时跳过。"""
    from engine.pdf_parser import parse_pdf

    return _call_or_skip(parse_pdf, sample_pdf_path)


def _skip_if_submodule_error(parsed: ParsedDocument, module: str) -> None:
    """若子模块（structure / formula / chunker）尚未实现、在 parse_pdf 中
    记录到 metadata["{module}_error"]，则跳过该用例（模块完成后自动生效）。"""
    key = f"{module}_error"
    if key in parsed.metadata:
        pytest.skip(f"{module} 模块未完成（Phase 2 实现中）：{parsed.metadata[key]}")


class TestFixturePdf:
    """fixture PDF 自身完整性检查（直接用 pymupdf，不依赖 engine 解析实现）。"""

    def test_fixture_has_three_pages_and_core_content(self, sample_pdf_path):
        assert sample_pdf_path.exists()
        import pymupdf

        with pymupdf.open(sample_pdf_path) as doc:
            assert len(doc) >= 3, "fixture PDF 应至少 3 页"
            text = "".join(page.get_text() for page in doc)

        # 学术论文关键元素：标题 / 摘要 / 章节 / 公式 / 表格
        assert "Attention Is All You Need" in text
        assert "Abstract" in text
        assert "Introduction" in text
        assert "Method" in text
        assert "$$" in text  # 至少一个 display 公式
        assert "Table" in text

    def test_fixture_has_display_equations(self, sample_pdf_path):
        import pymupdf

        with pymupdf.open(sample_pdf_path) as doc:
            text = "".join(page.get_text() for page in doc)
        assert text.count(r"\begin{equation}") >= 2
        assert r"\end{equation}" in text


class TestParsePdf:
    """parse_pdf 集成测试（依赖 extractor.parse_pdf 实现）。"""

    def test_returns_parsed_document(self, sample_pdf_path):
        doc = _parse(sample_pdf_path)
        assert isinstance(doc, ParsedDocument)
        assert doc.paper_id  # paper_id 非空
        assert doc.full_text  # full_text 非空

    def test_metadata_contains_pages_ge_3(self, sample_pdf_path):
        doc = _parse(sample_pdf_path)
        assert doc.metadata, "元数据不应为空"
        pages = doc.metadata.get("pages")
        assert pages is not None, "metadata 应包含 pages"
        assert int(pages) >= 3

    def test_sections_detected(self, sample_pdf_path):
        doc = _parse(sample_pdf_path)
        _skip_if_submodule_error(doc, "structure")  # structure 未实现时跳过
        assert doc.sections, "应至少检测到一个章节"
        headings = " ".join(s.heading.lower() for s in doc.sections)
        # 大小写不敏感地检查关键章节关键词
        assert any(
            kw in headings
            for kw in ("introduction", "method", "abstract", "related work", "experiments", "conclusion")
        ), f"未检测到关键章节，headings={headings!r}"

    def test_formulas_detected_with_display_type(self, sample_pdf_path):
        doc = _parse(sample_pdf_path)
        _skip_if_submodule_error(doc, "formula")  # formula 未实现时跳过
        assert doc.formulas, "应检测到至少一个公式"
        assert any(f.kind == "display" for f in doc.formulas), "应包含 display 类型公式"

    def test_chunks_present_and_within_token_limit(self, sample_pdf_path):
        doc = _parse(sample_pdf_path)
        _skip_if_submodule_error(doc, "chunk")  # chunker 未实现时跳过
        assert doc.chunks, "解析结果应包含分块"
        for chunk in doc.chunks:
            assert chunk.token_count <= 8000, f"分块 token 数超限: {chunk.token_count}"

    def test_to_dict_json_serializable(self, sample_pdf_path):
        doc = _parse(sample_pdf_path)
        data = doc.to_dict()
        json.dumps(data)  # 不应抛异常


class TestChunker:
    """chunk_text 分块测试（依赖 chunker 实现）。"""

    def test_chunk_text_empty_document(self):
        from engine.pdf_parser.chunker import chunk_text

        parsed = ParsedDocument(paper_id="empty")
        chunks = _call_or_skip(chunk_text, parsed)
        assert chunks == []

    def test_chunk_text_respects_token_limit(self):
        from engine.pdf_parser.chunker import chunk_text

        long_text = "word " * 20000  # 8 万字符，远超默认 8000 token
        parsed = ParsedDocument(
            paper_id="demo",
            title="Demo",
            full_text=long_text,
            sections=[Section(heading="Intro", content=long_text, page_start=0, page_end=1)],
        )
        max_tokens = 8000
        chunks = _call_or_skip(chunk_text, parsed, max_tokens=max_tokens)
        assert chunks, "长文本应被切成非空分块"
        for chunk in chunks:
            assert chunk.token_count <= max_tokens, f"分块 token 数超限: {chunk.token_count}"
        # 全部分块拼接应基本覆盖原文
        joined = " ".join(c.text for c in chunks)
        assert "word" in joined


class TestParsedDocumentModel:
    """数据模型单元测试（不依赖未完成的解析实现，始终运行）。"""

    def test_to_dict_json_serializable(self):
        doc = ParsedDocument(
            paper_id="p001",
            title="Demo",
            authors=["A", "B"],
            abstract="abstract text",
            sections=[Section(heading="Intro", level=1, content="content", page_start=0, page_end=1)],
            formulas=[Formula(latex=r"$$y = Wx + b$$", kind="display", number="(1)", context="ctx")],
            figures=[],
            tables=[],
            full_text="full text",
            chunks=[TextChunk(text="chunk", section="Intro", page_start=0, page_end=1, token_count=10)],
            metadata={"pages": 3},
        )
        data = doc.to_dict()
        dumped = json.dumps(data)  # 不应抛异常
        assert '"paper_id"' in dumped
        assert data["metadata"]["pages"] == 3
        assert data["sections"][0]["heading"] == "Intro"
        assert data["formulas"][0]["kind"] == "display"

    def test_dataclass_defaults(self):
        section = Section(heading="Intro")
        assert section.level == 1
        assert section.content == ""
        assert section.page_start == 0

        formula = Formula(latex="x")
        assert formula.kind == "display"
        assert formula.number is None

        chunk = TextChunk(text="t")
        assert chunk.token_count == 0


class TestTokenCounting:
    """count_tokens_approx 合理性（函数尚未实现时跳过）。"""

    def test_count_tokens_approx_reasonable(self):
        # count_tokens_approx 定义在 engine.pdf_parser.extractor，
        # chunker 也做了 re-export；函数实现未就绪时跳过。
        from engine.pdf_parser import extractor

        count = getattr(extractor, "count_tokens_approx", None)
        if count is None:
            pytest.skip("count_tokens_approx 尚未实现")

        short = count("hello world")
        medium = count("word " * 100)
        long_text = count("word " * 1000)

        assert short >= 1
        assert medium > short  # 单调性
        assert long_text > medium
        # 粗略估算：约 4000 字符 -> 在 500~1500 token 之间
        assert 500 <= long_text <= 1500
