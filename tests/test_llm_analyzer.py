"""LLM 分析引擎测试（使用 Mock Provider）。"""

import pytest


class MockLLMProvider:
    """测试用 Mock Provider。"""

    model_name = "mock-model"
    max_context_tokens = 64000

    async def generate(self, prompt, system_prompt="", **kwargs):
        return '{"summary": "mock summary"}'

    def count_tokens(self, text):
        return max(1, len(text) // 4)


@pytest.fixture
def mock_provider():
    return MockLLMProvider()


def test_analyze_paper_returns_result(mock_provider):
    """分析应返回 AnalysisResult。"""
    from engine.llm import analyze_paper

    # TODO(Phase 3): 构造 ParsedDocument fixture 后完善测试
    # result = await analyze_paper(parsed_doc, mock_provider)
    # assert result.summary == "mock summary"
    pass


def test_extract_json_from_response():
    """应从含 markdown code fence 的响应中提取 JSON。"""
    from engine.utils.text_utils import extract_json_from_response

    text = '```json\n{"key": "value"}\n```'
    assert extract_json_from_response(text) == '{"key": "value"}'
