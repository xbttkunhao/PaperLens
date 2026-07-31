"""engine.llm - LLM 分析引擎。

公开 API：
    analyze_paper(parsed_doc, provider, options) -> AnalysisResult
"""

from engine.llm.analyzer import analyze_paper, AnalysisResult

__all__ = ["analyze_paper", "AnalysisResult"]
