"""LLM 分析编排器。

负责：
- 多轮 LLM 调用编排
- 并行执行独立分析任务
- map-reduce 处理超长论文
- 重试与错误处理
- 响应解析（含非标准 JSON 的 fallback）
"""

from __future__ import annotations

from dataclasses import dataclass, field

from engine.pdf_parser.extractor import ParsedDocument
from engine.llm.base import BaseLLMProvider


@dataclass
class FormulaExplanation:
    """公式解释。"""

    latex: str
    explanation: str
    variables: dict[str, str] = field(default_factory=dict)


@dataclass
class ExperimentalResults:
    """实验结果总结。"""

    setup: str = ""
    results: str = ""
    conclusion: str = ""


@dataclass
class AnalysisResult:
    """论文分析结果。"""

    paper_id: str
    summary: str = ""
    core_contributions: list[str] = field(default_factory=list)
    method_flowchart: str = ""  # Mermaid 语法
    formula_explanations: list[FormulaExplanation] = field(default_factory=list)
    experimental_results: ExperimentalResults = field(default_factory=ExperimentalResults)
    reviewer_questions: list[str] = field(default_factory=list)
    raw_responses: dict = field(default_factory=dict)  # 调试用

    def to_dict(self) -> dict:
        """序列化为可 JSON 序列化的字典。"""
        return {
            "paper_id": self.paper_id,
            "summary": self.summary,
            "core_contributions": self.core_contributions,
            "method_flowchart": self.method_flowchart,
            "formula_explanations": [
                {"latex": f.latex, "explanation": f.explanation, "variables": f.variables}
                for f in self.formula_explanations
            ],
            "experimental_results": {
                "setup": self.experimental_results.setup,
                "results": self.experimental_results.results,
                "conclusion": self.experimental_results.conclusion,
            },
            "reviewer_questions": self.reviewer_questions,
        }


async def analyze_paper(
    parsed_doc: ParsedDocument,
    provider: BaseLLMProvider,
    options: dict | None = None,
    progress_callback=None,
) -> AnalysisResult:
    """分析论文，生成结构化结果。

    TODO(Phase 3): 完整实现：
    - 并行执行独立分析任务（asyncio.gather）
    - map-reduce 长论文处理
    - 指数退避重试
    - JSON 响应解析与 fallback
    """
    raise NotImplementedError("Phase 3 实现")
