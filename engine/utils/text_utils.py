"""通用文本处理工具。"""

from __future__ import annotations

import ast
import json
import logging
import re

logger = logging.getLogger(__name__)


def normalize_whitespace(text: str) -> str:
    """将连续空白字符规范化为单个空格。"""
    return re.sub(r"\s+", " ", text).strip()


def extract_json_from_response(text: str) -> str:
    """从 LLM 响应中提取 JSON 内容。

    处理 LLM 常见问题：添加 markdown code fence、额外说明文字等。
    TODO(Phase 3): 完善正则 fallback 解析。
    """
    # 去掉 markdown code fence
    text = re.sub(r"```(?:json)?", "", text)
    # 找到第一个 { 到最后一个 } 之间的内容
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]
    return text


def parse_json_response(text: str) -> dict | None:
    """从 LLM 响应解析 JSON dict。

    流程：
    1. 用 extract_json_from_response 提取 JSON 子串
    2. json.loads 解析
    3. 成功返回 dict，失败（不是 dict 或解析错误）返回 None

    容错处理（LLM 常见输出问题）：
    - 额外说明文字、markdown code fence：由 extract_json_from_response 处理
    - JSON 尾随逗号（数组/对象末尾多余逗号）：清理后重试
    - Python 风格布尔/None（True/False/None）：转为 JSON 小写形式后重试
    - JSON 字符串内未转义的 LaTeX 反斜杠（如 \\Delta → \\\\Delta）：修复后重试
    - Python 风格单引号 dict（ast.literal_eval 兜底）

    Args:
        text: LLM 返回的原始文本。

    Returns:
        解析出的 dict；无法解析或结果不是 dict 时返回 None。
    """
    if not isinstance(text, str) or not text.strip():
        return None

    json_str = extract_json_from_response(text).strip()
    if not json_str:
        return None

    def _to_dict_or_none(parsed: object) -> dict | None:
        """仅当解析结果为 dict 时返回，否则返回 None。"""
        return parsed if isinstance(parsed, dict) else None

    def _py_to_json(s: str) -> str:
        """转换 Python 风格布尔/None 为 JSON 小写形式（True->true / False->false / None->null）。

        仅作为兜底，可能误替换字符串字面量，但换取更高的解析成功率。
        """
        return s.replace("True", "true").replace("False", "false").replace("None", "null")

    def _fix_invalid_escapes(s: str) -> str:
        """修复 JSON 字符串中未转义的 LaTeX 反斜杠（如 \\Delta）。

        JSON 中 \\X（X 不是合法转义字符）是非法的；LLM 输出含 \\Delta 等 LaTeX
        时经常不转义，导致 json.loads 报 "Invalid \\escape"。此处把非法反斜杠
        转义为字面量双反斜杠（\\D → \\\\D），合法且保留原意。
        """
        return re.sub(r'\\(?!["\\/bfnrtu])', r"\\\\", s)

    # 候选字符串管线（可累积组合）：
    #   1. 原始文本（覆盖绝大多数正常响应）
    #   2. 清理尾随逗号（LLM 常在数组/对象末尾多打一个逗号）
    #   3. 转换 Python 布尔/None
    #   4. 修复未转义 LaTeX 反斜杠（实验类论文常见：\\Delta、\\omega 等）
    #   5. 各类组合
    strip_comma = re.sub(r",(\s*[}\]])", r"\1", json_str)
    fix_escapes = _fix_invalid_escapes(json_str)
    candidates = [
        json_str,
        strip_comma,
        _py_to_json(json_str),
        _py_to_json(strip_comma),
        fix_escapes,
        _py_to_json(fix_escapes),
    ]

    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            return parsed

    # 最终兜底：Python 风格单引号 dict（ast.literal_eval 仅解析字面量，安全）
    try:
        parsed = ast.literal_eval(json_str)
    except (ValueError, SyntaxError, TypeError, MemoryError):
        return None
    return _to_dict_or_none(parsed)


def truncate_text(text: str, max_chars: int = 12000) -> str:
    """截断文本到最大字符数，保留尾部避免截断语义。"""
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n...[截断]..."


# Mermaid 节点标签中需要加引号才能安全解析的特殊字符
_MERMAID_SPECIAL = re.compile(r"[(){};]")


def sanitize_mermaid(text: str) -> str:
    """修复 LLM 生成的 Mermaid 流程图常见语法问题。

    问题：节点标签含未加引号的特殊字符（如括号 `too(k) = ...`）时，
    Mermaid 解析器会报 "Parse error ... got 'PS'" 之类错误。

    处理：对 `节点[标签]` 中、且标签含特殊字符（且非节点形状语法如
    `[(数据库)]` / `{判断}`）的标签，用双引号包裹：
        K[引入外层间跳跃too(k) = too0]  ->  K["引入外层间跳跃too(k) = too0"]

    Args:
        text: 原始 Mermaid 流程图文本。

    Returns:
        清洗后的 Mermaid 文本；无法解析时保持原样。
    """
    if not text:
        return ""

    def _fix(m: re.Match) -> str:
        label = m.group(1).strip()
        # 空标签、已加引号、或节点形状语法（[(...] / {[...] 等）→ 不改动
        if not label or label.startswith(('"', "'", "(", "{", "[", "/")):
            return m.group(0)
        if _MERMAID_SPECIAL.search(label):
            logger.warning("Mermaid 标签含特殊字符，已加引号修正：%r", label[:60])
            return f'["{label}"]'
        return m.group(0)

    return re.sub(r"\[([^\]]*)\]", _fix, text)


# 数学信号：LaTeX 命令（\Delta 等）或希腊字母（Δ ω 等）
_MATH_SIGNAL_RE = re.compile(r"\\[a-zA-Z]+|[α-ωΑ-Ω]")
# 数学 token 内部禁止出现的字符：空白、sanitize 占位符（\x00）、中文字符、
# 常见标点。中文字符和标点都作为 token 边界，避免把整句中文误包进数学
# （如"由涨落耗散定理从RIXS谱提取χ"只包裹 χ 本身）。
_MATH_TOKEN_CHAR = r"[^\s\x00一-鿿，。；：、（）()【】「」『』\"'.,;:!?]"
# 含数学信号的连续片段（前后均以空白/标点/占位符为界）
_MATH_TOKEN_RE = re.compile(
    rf"{_MATH_TOKEN_CHAR}*\\[a-zA-Z]+{_MATH_TOKEN_CHAR}*|"
    rf"{_MATH_TOKEN_CHAR}*[α-ωΑ-Ω]{_MATH_TOKEN_CHAR}*"
)


def ensure_latex_math(text: str) -> str:
    """将未用 $...$ 包裹的裸数学片段自动包裹为 $...$（供 KaTeX 渲染）。

    背景：LLM 输出实验结果等段落时，即使提示词要求 $...$，仍可能输出裸数学
    （如 `2Δ0~130 meV`、`\\Delta_0`），KaTeX 无法渲染。本函数兜底修正。

    保守策略（避免误伤普通文本）：
    - 仅包裹含 LaTeX 命令（\\xxx）或希腊字母（Δ ω α…）的连续非空白片段
    - 已用 $...$ / $$...$$ 包裹的内容原样保留，不做二次包裹

    Args:
        text: LLM 原始文本。

    Returns:
        数学片段被 $...$ 包裹的文本。
    """
    if not text:
        return ""
    # 1. 保护已包裹的数学片段（防止二次包裹）
    protected: list[str] = []

    def _keep(m: re.Match) -> str:
        protected.append(m.group(0))
        return f"\x00M{len(protected) - 1}\x00"

    tmp = re.sub(r"\$\$.*?\$\$|\$[^$\n]+\$", _keep, text, flags=re.DOTALL)
    # 2. 包裹裸数学片段
    tmp = _MATH_TOKEN_RE.sub(lambda m: f"${m.group(0)}$", tmp)
    # 3. 还原受保护的数学
    for i, piece in enumerate(protected):
        tmp = tmp.replace(f"\x00M{i}\x00", piece)
    return tmp


def sanitize_llm_text(text: str) -> str:
    """清洗 LLM 生成的叙述性文本，保证安全渲染。

    背景：LLM 常在正文中输出裸数学符号（如 `2Δ0~130 meV`、`Tc=107 K`），
    并泄漏 LaTeX 间距符号 `~`。裸 `~` 在 markdown 渲染时可能被当作删除线
    语法，导致整段文字被错误划线。

    处理：
    1. 保护 `$...$` / `$$...$$` 数学片段（供 KaTeX 渲染，不被转义）
    2. 非数学部分：转义所有裸 `~` 为 `\\~`（显示为字面 `~`，避免删除线）
    3. 还原数学片段

    Args:
        text: LLM 原始文本。

    Returns:
        可安全经 markdown 渲染的文本。
    """
    if not text:
        return ""
    # 1. 保护数学片段
    protected: list[str] = []

    def _keep(m: re.Match) -> str:
        protected.append(m.group(0))
        return f"\x00MATH{len(protected) - 1}\x00"

    processed = re.sub(r"\$\$.*?\$\$|\$[^$\n]+\$", _keep, text, flags=re.DOTALL)
    # 2. 转义裸 ~（防止被解析为删除线）
    processed = processed.replace("~", "\\~")
    # 3. 还原数学片段
    for i, piece in enumerate(protected):
        processed = processed.replace(f"\x00MATH{i}\x00", piece)
    return processed
