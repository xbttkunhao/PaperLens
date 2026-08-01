"""LLM 分析引擎测试（使用 Mock LLM Provider，不调用真实 API）。

覆盖 analyze_paper 的核心行为：
1. 返回 AnalysisResult，paper_id 正确
2. 六类字段全部填充
3. 尊重 options（只开 summary → 其他字段为空、调用次数为 1）
4. 响应解析失败时不崩溃（字段为空、raw_responses 记录错误）
5. 公式解释正确解析为 FormulaExplanation
6. 空 ParsedDocument 不崩溃、返回空结果
7. extract_json_from_response 工具函数

说明：
- engine/llm 由其他 agent 并行开发。所有依赖 analyze_paper 的用例都通过
  _analyze_or_skip 包装：模块未就绪（导入失败 / NotImplementedError）时
  pytest.skip，模块完成后用例自动生效。
- 本文件不调用任何网络 / 真实 LLM API，运行快速、无外部依赖。

Mock Provider 设计：
- MockLLMProvider 暴露与真实 Provider（DeepSeekProvider / ClaudeProvider）
  相同的 generate / count_tokens / max_context_tokens / model_name 接口，
  可无缝传给 analyze_paper。
- generate 根据 prompt 中的中文关键词返回预设 JSON（见 DEFAULT_RESPONSES），
  关键词与 engine/llm/prompts.py 的六类 Prompt 中文词对齐。
- self.calls 记录每次调用传入的 prompt，便于断言调用次数与顺序。
"""

import json

import pytest

from engine.pdf_parser.extractor import Formula, ParsedDocument, Section, TextChunk

# 模块未实现时整体跳过（pytest.importorskip 在导入失败时抛出 Skipped 异常）
analyzer_mod = pytest.importorskip(
    "engine.llm.analyzer",
    reason="engine.llm.analyzer 尚未实现，跳过 LLM 分析引擎测试",
)
AnalysisResult = analyzer_mod.AnalysisResult
FormulaExplanation = analyzer_mod.FormulaExplanation

# 六类分析任务的 options 开关约定（与 AnalysisResult 字段、prompts.py 一一对应）。
# 注意：真实实现的 options 具体键名可能微调；若后续实现不同导致本测试失败，
# 请同步修正这里与 all_options / OPTION_KEYS。
OPTION_KEYS = ("summary", "contributions", "method", "formulas", "experiments", "reviewer")


class MockLLMProvider:
    """测试用 Mock Provider：不调用真实 API，按关键词返回预设 JSON。

    响应匹配规则：
    - responses 为 {关键词: JSON 字符串} 映射；
    - generate 时在 prompt 中查找关键词，命中则返回对应 JSON；
    - 全部未命中则回退到 responses["default"]（缺省返回 summary 型 JSON）。
    """

    model_name = "mock-model"
    max_context_tokens = 64000

    # 默认响应：覆盖六类任务。JSON 结构需与 prompts.py 中的输出格式约定一致。
    DEFAULT_RESPONSES = {
        "摘要": '{"summary": "这是一个由 Mock Provider 生成的测试摘要。"}',
        "贡献": '{"contributions": ["提出了一种新的注意力机制", "验证了方法在多种任务上的有效性"]}',
        "Mermaid": '{"flowchart": "graph TD; A[输入] --> B[处理] --> C[输出]"}',
        "公式": (
            '{"formulas": [{"latex": "y = Wx + b", '
            '"explanation": "线性变换，将输入映射到输出。", '
            '"variables": {"W": "权重矩阵", "b": "偏置向量"}}]}'
        ),
        "实验": (
            '{"setup": "使用 WMT14 数据集", '
            '"results": "本方法比 baseline 提升 2 个点", '
            '"conclusion": "方法有效"}'
        ),
        "审稿": '{"questions": ["基线选择是否公平？", "消融实验是否充分？"]}',
    }

    def __init__(self, responses=None):
        """responses 覆盖默认映射（用于构造异常场景），不传则使用 DEFAULT_RESPONSES。"""
        self.responses = dict(responses) if responses else dict(self.DEFAULT_RESPONSES)
        self.calls = []  # 记录调用历史（每次的 prompt 文本），便于断言

    async def generate(self, prompt, system_prompt="", **kwargs):
        """模拟 LLM 调用：记录 prompt，按关键词返回预设 JSON 字符串。"""
        self.calls.append(prompt)
        return self._response_for(prompt)

    def _response_for(self, prompt: str) -> str:
        """根据 prompt 关键词选择响应；未命中任何关键词时回退到 default。"""
        for keyword, resp in self.responses.items():
            if keyword in prompt:
                return resp
        return self.responses.get("default", '{"summary": "mock"}')

    def count_tokens(self, text: str) -> int:
        """粗略估算 token 数（与真实 Provider 相同的近似公式）。"""
        return max(1, len(text) // 4)


def make_doc(paper_id="test-1", text="..."):
    """构造一个假 ParsedDocument，模拟 parse_pdf 的输出结构。

    注意：直接构造数据类，不依赖 parse_pdf 的 PDF 解析实现，
    因此该辅助函数在所有阶段都能正常运行。
    """
    doc = ParsedDocument(paper_id=paper_id, title="Test Paper", full_text=text)
    doc.abstract = "这是一个测试摘要。"
    doc.sections = [Section(heading="Introduction", content="引言内容")]
    doc.formulas = [Formula(latex="y = Wx + b", kind="display")]
    doc.chunks = [TextChunk(text="分块内容", token_count=10)]
    doc.metadata["pages"] = 3
    return doc


def all_options(on: bool) -> dict:
    """构造六类任务全开 / 全关的 options 字典（键名与 analyze_paper 的 _STAGE_KEYS 对齐）。"""
    return {key: on for key in OPTION_KEYS}


async def _analyze_or_skip(parsed_doc, provider, **kwargs):
    """调用真实 analyze_paper；模块未就绪（导入失败 / NotImplementedError）时跳过测试。"""
    try:
        from engine.llm import analyze_paper
    except ImportError as exc:  # engine.llm 尚不可用
        pytest.skip(f"engine.llm 不可用：{exc}")

    try:
        return await analyze_paper(parsed_doc, provider, **kwargs)
    except NotImplementedError as exc:  # Phase 3 实现中
        pytest.skip(f"analyze_paper 尚未实现（Phase 3 开发中）：{exc}")


@pytest.fixture
def mock_provider():
    """默认 Mock Provider（六类任务均返回预设 JSON）。"""
    return MockLLMProvider()


# ---------------------------------------------------------------------------
# analyze_paper 核心测试
# ---------------------------------------------------------------------------


async def test_analyze_paper_returns_result(mock_provider):
    """analyze_paper 应返回 AnalysisResult，paper_id 正确，且结果可序列化。"""
    doc = make_doc(paper_id="test-1")
    result = await _analyze_or_skip(doc, mock_provider)

    assert isinstance(result, AnalysisResult)
    assert result.paper_id == "test-1"
    assert mock_provider.calls, "analyze_paper 应至少调用一次 provider.generate"
    # 结果应可 JSON 序列化（供前端 / API 返回）
    json.dumps(result.to_dict())


async def test_analyze_paper_fills_all_fields():
    """Mock 返回完整六类 JSON 时，所有字段都应被填充。"""
    doc = make_doc()
    provider = MockLLMProvider()
    result = await _analyze_or_skip(doc, provider, options=all_options(True))

    assert result.summary, "摘要应为非空字符串"
    assert result.core_contributions, "核心贡献应为非空列表"
    assert isinstance(result.core_contributions, list)
    assert result.method_flowchart, "方法流程图应为非空 Mermaid 文本"
    assert result.formula_explanations, "公式解释应为非空列表"
    assert result.experimental_results.setup, "实验设置应为非空"
    assert result.experimental_results.results, "实验结果应为非空"
    assert result.experimental_results.conclusion, "实验结论应为非空"
    assert result.reviewer_questions, "审稿问题应为非空列表"


async def test_analyze_paper_respects_options():
    """options 只开 summary 时，其他字段为空，且调用次数等于开启任务数（1 次）。"""
    doc = make_doc()
    provider = MockLLMProvider()
    options = all_options(False)
    options["summary"] = True  # 只开启摘要任务

    result = await _analyze_or_skip(doc, provider, options=options)

    # 开启的任务：摘要被填充
    assert result.summary
    # 未开启的任务：字段均为空
    assert result.core_contributions == []
    assert result.method_flowchart == ""
    assert result.formula_explanations == []
    assert result.experimental_results.setup == ""
    assert result.experimental_results.results == ""
    assert result.experimental_results.conclusion == ""
    assert result.reviewer_questions == []
    # 只应调用一次 provider.generate
    assert len(provider.calls) == 1, f"只应调用 1 次，实际 {len(provider.calls)} 次"


async def test_analyze_paper_handles_parse_failure():
    """Mock 返回非 JSON 文本时：不崩溃、对应字段为空、raw_responses 记录错误。"""
    doc = make_doc()
    responses = dict(MockLLMProvider.DEFAULT_RESPONSES)
    responses["实验"] = "这不是合法 JSON，而是一段普通文本"
    provider = MockLLMProvider(responses)

    result = await _analyze_or_skip(doc, provider, options=all_options(True))

    # 不崩溃，仍是 AnalysisResult
    assert isinstance(result, AnalysisResult)
    # 实验任务解析失败 → 对应字段为空
    assert result.experimental_results.setup == ""
    assert result.experimental_results.results == ""
    assert result.experimental_results.conclusion == ""
    # 其他任务不受影响，仍被正常填充
    assert result.summary
    assert result.core_contributions
    # raw_responses 应记录错误：analyzer 以 "{key}_error" 键记录失败信息（便于调试）
    errors = {k: v for k, v in result.raw_responses.items() if k.endswith("_error")}
    assert errors, "raw_responses 应记录解析错误"
    assert "experiments_error" in errors, "应记录实验任务的解析错误"
    assert errors["experiments_error"], "实验任务的错误信息应为非空"


async def test_formula_explanations_parsed():
    """公式 JSON 应正确解析为 FormulaExplanation，latex/explanation/variables 正确。"""
    doc = make_doc()
    provider = MockLLMProvider()
    result = await _analyze_or_skip(doc, provider, options=all_options(True))

    assert result.formula_explanations, "应解析出至少一个公式解释"
    fe = result.formula_explanations[0]
    assert isinstance(fe, FormulaExplanation)
    assert fe.latex == "y = Wx + b"
    assert fe.explanation, "公式解释文本应为非空"
    assert fe.variables == {"W": "权重矩阵", "b": "偏置向量"}, (
        f"变量解释不正确：{fe.variables}"
    )


async def test_analyze_paper_with_empty_doc():
    """空 ParsedDocument（无 full_text）不崩溃，返回空结果（字段均为默认空值）。"""
    doc = make_doc(paper_id="empty-doc", text="")
    # 使用全空的响应：即使实现仍对空文档发起调用，字段也保持为空
    empty_responses = {
        "摘要": '{"summary": ""}',
        "贡献": '{"contributions": []}',
        "Mermaid": '{"flowchart": ""}',
        "公式": '{"formulas": []}',
        "实验": '{"setup": "", "results": "", "conclusion": ""}',
        "审稿": '{"questions": []}',
    }
    provider = MockLLMProvider(empty_responses)

    result = await _analyze_or_skip(doc, provider, options=all_options(True))

    assert isinstance(result, AnalysisResult)
    assert result.paper_id == "empty-doc"
    # 空文档 → 所有字段均为默认空值
    assert result.summary == ""
    assert result.core_contributions == []
    assert result.method_flowchart == ""
    assert result.formula_explanations == []
    assert result.experimental_results.setup == ""
    assert result.experimental_results.results == ""
    assert result.experimental_results.conclusion == ""
    assert result.reviewer_questions == []


# ---------------------------------------------------------------------------
# 工具函数测试（不依赖 analyze_paper 实现，始终运行）
# ---------------------------------------------------------------------------


def test_extract_json_from_response():
    """应从含 markdown code fence 的响应中提取 JSON。"""
    from engine.utils.text_utils import extract_json_from_response

    text = '```json\n{"key": "value"}\n```'
    assert extract_json_from_response(text) == '{"key": "value"}'


def test_extract_json_plain():
    """应直接返回本身就是 JSON 的响应。"""
    from engine.utils.text_utils import extract_json_from_response

    assert extract_json_from_response('{"a": 1}') == '{"a": 1}'


def test_extract_json_with_surrounding_text():
    """应从夹杂说明文字的响应中提取首个 {...} 内容。"""
    from engine.utils.text_utils import extract_json_from_response

    text = "这是分析结果：\n{\"a\": 1}\n以上为结论"
    assert extract_json_from_response(text) == '{"a": 1}'


# ---------------------------------------------------------------------------
# 原文引用（evidence）测试
# ---------------------------------------------------------------------------


async def test_summary_evidence_parsed_and_page_located():
    """摘要 evidence 应解析为 SourceRef，并在正文中匹配出页码。"""
    doc = make_doc()
    doc.full_text = "引言文本。核心论断句：该方法显著提升了性能。后续内容。"
    doc.metadata["pages"] = 3
    responses = dict(MockLLMProvider.DEFAULT_RESPONSES)
    responses["摘要"] = json.dumps(
        {
            "summary": "测试摘要。",
            "evidence": [{"claim": "方法显著提升性能", "quote": "该方法显著提升了性能"}],
        },
        ensure_ascii=False,
    )
    provider = MockLLMProvider(responses)

    result = await _analyze_or_skip(doc, provider, options=all_options(True))

    assert result.summary_evidence, "应解析出摘要原文引用"
    ref = result.summary_evidence[0]
    assert ref.claim == "方法显著提升性能"
    assert ref.quote == "该方法显著提升了性能"
    assert 1 <= ref.page <= 3, f"页码应在 1-3 之间，实际 {ref.page}"


async def test_evidence_with_section_marker():
    """quote 携带 [§N] 段落标记时，直接取对应 chunk 的 page_start。"""
    doc = make_doc()
    doc.chunks = [
        TextChunk(text="第一段内容", page_start=1, token_count=10),
        TextChunk(text="第二段内容", page_start=2, token_count=10),
    ]
    responses = dict(MockLLMProvider.DEFAULT_RESPONSES)
    responses["摘要"] = json.dumps(
        {
            "summary": "测试摘要。",
            "evidence": [{"claim": "论断", "quote": "[§2] 第二段内容"}],
        },
        ensure_ascii=False,
    )
    provider = MockLLMProvider(responses)

    result = await _analyze_or_skip(doc, provider, options=all_options(True))

    ref = result.summary_evidence[0]
    assert ref.page == 2, f"[§2] 应定位到第 2 段（page_start=2），实际 {ref.page}"
    assert ref.quote == "第二段内容", "[§N] 标记应从 quote 中剥离"


async def test_contributions_new_format_with_quotes():
    """贡献新格式（含 quote 的 dict 列表）应同时解析出文本与原文引用。"""
    doc = make_doc()
    responses = dict(MockLLMProvider.DEFAULT_RESPONSES)
    responses["贡献"] = json.dumps(
        {
            "contributions": [
                {"contribution": "贡献一", "quote": "第一段原文"},
                {"contribution": "贡献二"},
            ]
        },
        ensure_ascii=False,
    )
    provider = MockLLMProvider(responses)

    result = await _analyze_or_skip(doc, provider, options=all_options(True))

    assert result.core_contributions == ["贡献一", "贡献二"]
    assert len(result.contributions_evidence) == 1, "只有带 quote 的贡献生成引用"
    assert result.contributions_evidence[0].claim == "贡献一"


async def test_contributions_old_format_compatible():
    """贡献旧格式（纯字符串列表）仍兼容，evidence 为空。"""
    result = await _analyze_or_skip(make_doc(), MockLLMProvider())

    assert result.core_contributions, "旧格式贡献列表应正常解析"
    assert result.contributions_evidence == [], "旧格式无 quote，evidence 应为空"


async def test_to_dict_includes_raw_responses_and_evidence():
    """to_dict() 应包含 raw_responses（调试）与 evidence 字段（原文引用）。"""
    result = await _analyze_or_skip(make_doc(), MockLLMProvider())

    d = result.to_dict()
    assert "raw_responses" in d, "to_dict 应保留 raw_responses（供排查 LLM 原始返回）"
    assert d["raw_responses"], "raw_responses 应非空"
    assert "summary_evidence" in d
    assert "contributions_evidence" in d
    assert isinstance(d["summary_evidence"], list)
