"""LLM 分析编排器。

负责：
- 六类分析任务的编排（摘要 / 核心贡献 / 方法流程图 / 公式解释 / 实验结果 / 审稿问题）
- 用 asyncio.gather 并行执行相互独立的分析任务
- 长论文的截断处理（MVP 阶段用截断；map-reduce 为未来增强）
- 任务级容错：单个任务失败不阻塞整体，错误记录到 raw_responses
- 响应解析（含非标准 JSON 的 fallback）

只依赖 BaseLLMProvider 抽象接口（provider.generate / count_tokens /
max_context_tokens），因此可用 Mock Provider 做无真实 LLM 的测试。
"""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, field
from typing import Any

from engine.pdf_parser.extractor import ParsedDocument
from engine.llm.base import BaseLLMProvider

# ---------------------------------------------------------------------------
# 跨模块导入（其他 agent 并行开发，可能暂时不存在或抛错，统一容错降级）
# ---------------------------------------------------------------------------
try:
    import engine.llm.prompts as _prompts
except Exception:  # noqa: BLE001 - prompts 由其他 agent 开发，未就绪时降级
    _prompts = None

try:
    from engine.utils import text_utils as _text_utils
except Exception:  # noqa: BLE001 - text_utils 由其他 agent 开发，未就绪时降级
    _text_utils = None


# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------
# 系统提示词：优先用 prompts 模块的 SYSTEM_REVIEWER，缺失时用内置默认值
_DEFAULT_SYSTEM_REVIEWER = "你是专业的学术论文审稿人，擅长快速、准确地提炼论文要点并提出批判性问题。"

# 六类分析任务的选项键名与中文标签
_STAGE_KEYS = ("summary", "contributions", "method", "formulas", "experiments", "reviewer")
_STAGE_LABELS = {
    "summary": "论文摘要",
    "contributions": "核心贡献",
    "method": "方法流程图",
    "formulas": "公式解释",
    "experiments": "实验结果",
    "reviewer": "审稿问题",
}

# 默认开启全部任务
_DEFAULT_OPTIONS = {key: True for key in _STAGE_KEYS}

# 模板名 -> _prompts 中的常量名
_PROMPT_NAMES = {
    "summary": "SUMMARY_PROMPT",
    "contributions": "CONTRIBUTIONS_PROMPT",
    "method": "METHOD_PROMPT",
    "formulas": "FORMULA_PROMPT",
    "experiments": "EXPERIMENTS_PROMPT",
    "reviewer": "REVIEWER_PROMPT",
}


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


@dataclass
class _TaskOutput:
    """单个分析任务的内部返回：结构化结果 + 原始 LLM 响应。

    原始响应单独携带，供 analyze_paper 记录到 raw_responses（调试用）。
    """

    value: Any
    raw: str = ""


# ---------------------------------------------------------------------------
# Prompt 构建与 JSON 解析辅助
# ---------------------------------------------------------------------------
def _system_prompt() -> str:
    """获取系统提示词。"""
    if _prompts is not None:
        return getattr(_prompts, "SYSTEM_REVIEWER", _DEFAULT_SYSTEM_REVIEWER)
    return _DEFAULT_SYSTEM_REVIEWER


def _prompt_template(name: str) -> str | None:
    """从 prompts 模块取模板；缺失返回 None（由 _format_prompt 兜底）。"""
    if _prompts is None:
        return None
    return getattr(_prompts, name, None)


def _format_prompt(
    template: str | None,
    *,
    paper_text: str = "",
    paper_title: str = "",
    formulas_list: str = "",
) -> str:
    """填充 prompt 模板。

    - str.format 会忽略模板中不存在的多余关键字，因此统一传入三份上下文即可。
    - 若模板缺失或含未转义花括号导致 format 失败，回退到直接拼接论文文本，
      保证分析流程在 prompts 模块未就绪时仍可运行。
    """
    if template is None:
        base = (
            "请阅读以下论文，分析其内容，并以 JSON 格式输出结果。\n\n"
            f"论文标题：{paper_title}\n论文内容：\n{paper_text}"
        )
        return base + (f"\n\n[已识别公式列表]\n{formulas_list}" if formulas_list else "")
    try:
        return template.format(
            paper_text=paper_text,
            paper_title=paper_title,
            formulas_list=formulas_list,
        )
    except (KeyError, ValueError, IndexError, AttributeError):
        # 模板格式异常时手动替换占位符，尽量保留模板结构
        text = str(template)
        text = text.replace("{paper_text}", paper_text)
        text = text.replace("{paper_title}", paper_title)
        text = text.replace("{formulas_list}", formulas_list)
        return text


def _parse_json_response(text: str) -> dict:
    """从 LLM 响应解析 JSON 字典。

    优先级：
    1. text_utils.parse_json_response（若已由其他 agent 实现，预期返回 dict）
    2. text_utils.extract_json_from_response + json.loads
    3. 内置正则提取 JSON 片段 + json.loads（最终兜底）
    """
    if _text_utils is not None:
        # 优先使用已实现的 parse_json_response（若存在）
        parser = getattr(_text_utils, "parse_json_response", None)
        if parser is not None:
            try:
                out = parser(text)
                if isinstance(out, dict):
                    return out
                if isinstance(out, str):
                    return json.loads(out)
            except Exception:  # noqa: BLE001 - 解析器自身异常时继续回退
                pass
        # 回退：提取 JSON 片段再解析
        extractor = getattr(_text_utils, "extract_json_from_response", None)
        if extractor is not None:
            extracted = extractor(text)
            try:
                return json.loads(extracted)
            except json.JSONDecodeError:
                pass
    # 最终兜底：内置正则提取 + json.loads
    cleaned = re.sub(r"```(?:json)?", "", text)
    start, end = cleaned.find("{"), cleaned.rfind("}")
    body = cleaned[start : end + 1] if start != -1 and end > start else cleaned
    return json.loads(body)


async def _call_and_parse(
    provider: BaseLLMProvider,
    prompt: str,
    system_prompt: str = "",
) -> tuple[str, dict]:
    """调用 provider.generate 并解析 JSON，返回 (原始响应, 解析后 dict)。

    解析失败时抛出异常（由任务级容错统一处理）。
    """
    raw = await provider.generate(prompt, system_prompt=system_prompt)
    data = _parse_json_response(raw)
    return raw, data


async def _notify_progress(callback, stage: str, progress: float, message: str) -> None:
    """通知进度。兼容 async / sync 回调，回调失败不阻塞分析。"""
    if callback is None:
        return
    try:
        ret = callback(stage, progress, message)
        if asyncio.iscoroutine(ret):
            await ret
    except Exception:  # noqa: BLE001 - 进度回调失败不影响主流程
        pass


# ---------------------------------------------------------------------------
# 输入文本准备
# ---------------------------------------------------------------------------
def _safe_max_context(provider: BaseLLMProvider) -> int:
    """安全读取 provider.max_context_tokens，异常或缺失时用 64000 兜底。"""
    try:
        ctx = int(getattr(provider, "max_context_tokens", 0) or 0)
    except Exception:  # noqa: BLE001
        ctx = 0
    return ctx or 64_000


def _truncate_paper(
    parsed_doc: ParsedDocument,
    provider: BaseLLMProvider,
    budget: int,
    full_text: str,
) -> str:
    """按 token 预算截断论文文本。

    策略：
    - 优先按 parsed_doc.chunks 顺序拼接，直到累计 token 接近 budget（保持语义连贯）。
    - chunks 缺失或全为空时，回退到按字符截断（4 字符 ≈ 1 token）。
    """
    chunks = getattr(parsed_doc, "chunks", None) or []
    if chunks:
        parts: list[str] = []
        total = 0
        for c in chunks:
            text = (getattr(c, "text", None) or "").strip()
            if not text:
                continue
            tok = getattr(c, "token_count", 0) or provider.count_tokens(text)
            if parts and total + tok > budget:
                break
            parts.append(text)
            total += tok
        if parts:
            return "\n\n".join(parts)
    # 回退：字符截断
    max_chars = max(1, budget * 4)
    if _text_utils is not None and hasattr(_text_utils, "truncate_text"):
        return _text_utils.truncate_text(full_text, max_chars=max_chars)
    return full_text[:max_chars] + "\n...[截断]..."


def _prepare_paper_text(parsed_doc: ParsedDocument, provider: BaseLLMProvider) -> str:
    """准备输入 LLM 的论文全文。

    - 优先用 parsed_doc.full_text。
    - 超长（超过 provider.max_context_tokens 的一半）时截断，避免超出上下文。
    - MVP 阶段用截断即可；map-reduce（多轮总结再合并）是未来增强。
    """
    full_text = getattr(parsed_doc, "full_text", "") or ""
    if not full_text:
        return ""
    budget = max(1, _safe_max_context(provider) // 2)
    try:
        tokens = provider.count_tokens(full_text)
    except Exception:  # noqa: BLE001
        tokens = len(full_text) // 4
    if tokens <= budget:
        return full_text
    return _truncate_paper(parsed_doc, provider, budget, full_text)


def _format_formulas_list(parsed_doc: ParsedDocument) -> str:
    """将 parsed_doc.formulas 格式化为文本，供 FORMULA_PROMPT 使用。

    示例：
        - y = Wx + b（display）
        - L = -sum(y log p)（display）
    """
    formulas = getattr(parsed_doc, "formulas", None) or []
    lines: list[str] = []
    for f in formulas:
        latex = (getattr(f, "latex", "") or "").strip()
        kind = getattr(f, "kind", "") or "display"
        if latex:
            lines.append(f"- {latex}（{kind}）")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 解析结果提取辅助
# ---------------------------------------------------------------------------
def _as_str(value: Any, default: str = "") -> str:
    """安全转字符串。"""
    return str(value).strip() if value is not None else default


def _as_str_list(value: Any) -> list[str]:
    """把 LLM 返回的列表字段转成干净的 str 列表；非列表返回空列表。"""
    if not isinstance(value, list):
        return []
    return [str(v).strip() for v in value if str(v).strip()]


def _parse_formulas(data: dict) -> list[FormulaExplanation]:
    """从解析结果中提取公式解释列表。"""
    items = data.get("formulas", [])
    if not isinstance(items, list):
        return []
    result: list[FormulaExplanation] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        latex = _as_str(item.get("latex"))
        if not latex:  # latex 为空则跳过该条
            continue
        variables = item.get("variables") or {}
        if not isinstance(variables, dict):
            variables = {}
        result.append(
            FormulaExplanation(
                latex=latex,
                explanation=_as_str(item.get("explanation")),
                variables={str(k): str(v) for k, v in variables.items()},
            )
        )
    return result


# ---------------------------------------------------------------------------
# 六类分析任务（每个任务独立成函数）
#
# 每个函数：
#   1. 用模板构造 prompt（填充 paper_text / paper_title / formulas_list）
#   2. 调用 provider.generate
#   3. 解析 JSON 响应
#   4. 提取对应字段，构造结果
#   5. 返回 _TaskOutput(value, raw)；任何异常向上抛出，由编排器统一容错
# ---------------------------------------------------------------------------
async def _analyze_summary(
    provider: BaseLLMProvider,
    paper_text: str,
    paper_title: str,
    formulas_list: str,
) -> _TaskOutput:
    """任务 1：生成论文摘要。"""
    prompt = _format_prompt(
        _prompt_template("SUMMARY_PROMPT"),
        paper_text=paper_text,
        paper_title=paper_title,
        formulas_list=formulas_list,
    )
    raw, data = await _call_and_parse(provider, prompt, _system_prompt())
    # 兼容摘要可能出现在 "summary" 或 "abstract" 字段
    summary = _as_str(data.get("summary") or data.get("abstract"))
    return _TaskOutput(value=summary, raw=raw)


async def _analyze_contributions(
    provider: BaseLLMProvider,
    paper_text: str,
    paper_title: str,
    formulas_list: str,
) -> _TaskOutput:
    """任务 2：提取核心贡献列表。"""
    prompt = _format_prompt(
        _prompt_template("CONTRIBUTIONS_PROMPT"),
        paper_text=paper_text,
        paper_title=paper_title,
        formulas_list=formulas_list,
    )
    raw, data = await _call_and_parse(provider, prompt, _system_prompt())
    contributions = _as_str_list(data.get("contributions"))
    return _TaskOutput(value=contributions, raw=raw)


async def _analyze_method(
    provider: BaseLLMProvider,
    paper_text: str,
    paper_title: str,
    formulas_list: str,
) -> _TaskOutput:
    """任务 3：生成方法流程图（Mermaid 语法）。"""
    prompt = _format_prompt(
        _prompt_template("METHOD_PROMPT"),
        paper_text=paper_text,
        paper_title=paper_title,
        formulas_list=formulas_list,
    )
    raw, data = await _call_and_parse(provider, prompt, _system_prompt())
    # 兼容字段名 "flowchart" 或 "method"
    flowchart = _as_str(data.get("flowchart") or data.get("method"))
    return _TaskOutput(value=flowchart, raw=raw)


async def _analyze_formulas(
    provider: BaseLLMProvider,
    paper_text: str,
    paper_title: str,
    formulas_list: str,
) -> _TaskOutput:
    """任务 4：解释关键公式。

    将已识别的公式列表附加到论文文本中，帮助 LLM 聚焦关键公式。
    """
    input_text = paper_text
    if formulas_list:
        input_text = paper_text + "\n\n[已识别的公式列表]\n" + formulas_list
    prompt = _format_prompt(
        _prompt_template("FORMULA_PROMPT"),
        paper_text=input_text,
        paper_title=paper_title,
        formulas_list=formulas_list,
    )
    raw, data = await _call_and_parse(provider, prompt, _system_prompt())
    formulas = _parse_formulas(data)
    return _TaskOutput(value=formulas, raw=raw)


async def _analyze_experiments(
    provider: BaseLLMProvider,
    paper_text: str,
    paper_title: str,
    formulas_list: str,
) -> _TaskOutput:
    """任务 5：总结实验结果（设置 / 结果 / 结论）。"""
    prompt = _format_prompt(
        _prompt_template("EXPERIMENTS_PROMPT"),
        paper_text=paper_text,
        paper_title=paper_title,
        formulas_list=formulas_list,
    )
    raw, data = await _call_and_parse(provider, prompt, _system_prompt())
    exp = ExperimentalResults(
        setup=_as_str(data.get("setup")),
        results=_as_str(data.get("results")),
        conclusion=_as_str(data.get("conclusion")),
    )
    return _TaskOutput(value=exp, raw=raw)


async def _analyze_reviewer(
    provider: BaseLLMProvider,
    paper_text: str,
    paper_title: str,
    formulas_list: str,
) -> _TaskOutput:
    """任务 6：提出批判性审稿问题。"""
    prompt = _format_prompt(
        _prompt_template("REVIEWER_PROMPT"),
        paper_text=paper_text,
        paper_title=paper_title,
        formulas_list=formulas_list,
    )
    raw, data = await _call_and_parse(provider, prompt, _system_prompt())
    questions = _as_str_list(data.get("questions"))
    return _TaskOutput(value=questions, raw=raw)


# ---------------------------------------------------------------------------
# 编排器辅助
# ---------------------------------------------------------------------------
def _build_task_coro(
    key: str,
    provider: BaseLLMProvider,
    paper_text: str,
    paper_title: str,
    formulas_list: str,
):
    """根据任务 key 构造对应分析任务的协程。"""
    if key == "summary":
        return _analyze_summary(provider, paper_text, paper_title, formulas_list)
    if key == "contributions":
        return _analyze_contributions(provider, paper_text, paper_title, formulas_list)
    if key == "method":
        return _analyze_method(provider, paper_text, paper_title, formulas_list)
    if key == "formulas":
        return _analyze_formulas(provider, paper_text, paper_title, formulas_list)
    if key == "experiments":
        return _analyze_experiments(provider, paper_text, paper_title, formulas_list)
    if key == "reviewer":
        return _analyze_reviewer(provider, paper_text, paper_title, formulas_list)
    raise ValueError(f"未知分析任务: {key}")


def _default_value(key: str) -> Any:
    """任务失败时的空默认值。"""
    if key == "experiments":
        return ExperimentalResults()
    if key in ("contributions", "formulas", "reviewer"):
        return []
    return ""


def _apply_result(result: AnalysisResult, key: str, value: Any) -> None:
    """把某任务的解析结果写入 AnalysisResult 对应字段。"""
    if key == "summary":
        result.summary = value
    elif key == "contributions":
        result.core_contributions = value
    elif key == "method":
        result.method_flowchart = value
    elif key == "formulas":
        result.formula_explanations = value
    elif key == "experiments":
        result.experimental_results = value
    elif key == "reviewer":
        result.reviewer_questions = value


# ---------------------------------------------------------------------------
# 主入口
# ---------------------------------------------------------------------------
async def analyze_paper(
    parsed_doc: ParsedDocument,
    provider: BaseLLMProvider,
    options: dict | None = None,
    progress_callback=None,
) -> AnalysisResult:
    """分析论文，生成结构化结果。

    流程：
    1. 准备共享输入：paper_text（超长时截断）、paper_title、formulas_list
    2. 按 options 开启 0~6 个分析任务（默认全部开启）
    3. asyncio.gather 并行执行；单任务失败记录到 raw_responses 且不阻塞整体
    4. 汇总各任务结果到 AnalysisResult

    参数：
        parsed_doc: 论文解析结果。
        provider: BaseLLMProvider 实例（支持 Mock，便于无真实 LLM 测试）。
        options: 控制开启哪些任务，键名见 _STAGE_KEYS，值为 bool。
        progress_callback: async/sync 回调 (stage, progress, message)，progress ∈ [0,1]。
    """
    cfg = {**_DEFAULT_OPTIONS, **(options or {})}

    paper_title = (getattr(parsed_doc, "title", "") or "").strip()
    paper_text = _prepare_paper_text(parsed_doc, provider)
    formulas_list = _format_formulas_list(parsed_doc)

    result = AnalysisResult(paper_id=parsed_doc.paper_id)

    # 构造 (key, idx, coroutine) 列表；单任务协程构建失败也容错记录
    runners: list[tuple[str, int, Any]] = []
    for key in _STAGE_KEYS:
        if not cfg.get(key):
            continue
        try:
            coro = _build_task_coro(key, provider, paper_text, paper_title, formulas_list)
        except Exception as e:  # noqa: BLE001 - 任务构建失败不阻塞整体
            result.raw_responses[f"{key}_error"] = f"{type(e).__name__}: {e}"
            _apply_result(result, key, _default_value(key))
            continue
        runners.append((key, len(runners), coro))

    n = len(runners)
    if n == 0:
        # 全部任务被关闭或被禁用，直接返回空结果
        return result

    # 完成计数器（用可变容器以便在嵌套函数中递增）。
    # 进度必须单调递增：任务经 asyncio.gather 并行执行，完成顺序不保证，
    # 若按任务索引计算进度会前后跳动，故以"已完成任务数"为进度基准。
    completed: list[int] = [0]

    async def _run(key: str, i: int, coro: Any) -> None:
        label = _STAGE_LABELS.get(key, key)
        await _notify_progress(progress_callback, key, completed[0] / n, f"开始分析：{label}")
        try:
            output = await coro
            result.raw_responses[key] = output.raw
            _apply_result(result, key, output.value)
            completed[0] += 1
            await _notify_progress(progress_callback, key, completed[0] / n, f"完成分析：{label}")
        except Exception as e:  # noqa: BLE001 - 单任务失败不阻塞整体
            err = f"{type(e).__name__}: {e}"
            result.raw_responses[f"{key}_error"] = err
            _apply_result(result, key, _default_value(key))
            completed[0] += 1
            await _notify_progress(progress_callback, key, completed[0] / n, f"分析失败：{label}（{err}）")

    await asyncio.gather(*(_run(k, i, c) for k, i, c in runners))
    return result
