"""公式检测与提取。

负责：
- 正则检测论文全文中的 LaTeX 公式（主路径）
- 可选 marker(Nougat) 增强路径（懒加载，未安装时静默回退到正则）
- 公式分类（inline vs display，编号 vs 无编号）
- 提取公式编号（\\tag{...} 或行尾 (1) 形式）
- 关联公式与前后文段落（截取前后约 CONTEXT_CHARS 字符）

设计要点：
- 公式数量受限，避免海量误报（默认最多 50 个，可通过
  parsed.metadata["max_formulas"] 覆盖）。
- marker 不是项目强依赖：导入失败或缺少文本级公式转换能力时，
  一律静默回退到正则路径，绝不抛出异常。
- 检测顺序上先处理显示公式并打掩码，再检测内联公式，避免
  "$$" 被内联 "$" 正则误匹配。
"""

from __future__ import annotations

import re

from engine.pdf_parser.extractor import Formula, ParsedDocument

# ---------------------------------------------------------------------------
# 配置常量
# ---------------------------------------------------------------------------

#: 最多提取的公式数量（防止海量误报）。
MAX_FORMULAS = 50

#: 公式前后各截取多少字符作为上下文。
CONTEXT_CHARS = 100

#: 句子结束符，用于上下文按句截断（中文 + 英文标点）。
_SENTENCE_ENDINGS = "。！？!?."

#: 显示公式正则：\\begin{...} 数学环境（equation / align 等，含 * 变体）。
_ENV_RE = re.compile(
    r"\\begin\{((?:equation|align|eqnarray|gather|multline)\*?)\}(.+?)\\end\{\1\}",
    re.DOTALL,
)

#: 显示公式正则：$$...$$。
_DISPLAY_DOLLAR_RE = re.compile(r"\$\$(.+?)\$\$", re.DOTALL)

#: 显示公式正则：\\[...\\]。
_DISPLAY_BRACKET_RE = re.compile(r"\\\[(.+?)\\\]", re.DOTALL)

#: 内联公式正则：$...$（内容不含 $ 或换行，避免跨行误匹配）。
_INLINE_RE = re.compile(r"\$([^$\n]+)\$")


# ---------------------------------------------------------------------------
# 对外接口
# ---------------------------------------------------------------------------


def extract_formulas(parsed: ParsedDocument, max_formulas: int | None = None) -> ParsedDocument:
    """提取并整理论文中的公式，填充 parsed.formulas。

    优先尝试 marker(Nougat) 增强路径；不可用时使用正则主路径。
    无公式或全文为空时，parsed.formulas 置为空列表，绝不报错。

    Args:
        parsed: 待处理的解析文档。
        max_formulas: 最多保留的公式数；为 None 时依次取
            metadata["max_formulas"]、默认常量 MAX_FORMULAS。

    Returns:
        更新了 parsed.formulas 后的同一 ParsedDocument 实例。
    """
    # 兜底：确保每次调用都从干净状态开始
    parsed.formulas = []

    # 无有效文本时直接返回空列表
    if not parsed.full_text or not parsed.full_text.strip():
        return parsed

    # 公式数量上限：参数优先，其次 metadata 配置，最后模块默认值
    limit = max_formulas
    if limit is None:
        limit = parsed.metadata.get("max_formulas", MAX_FORMULAS)

    # 1) marker(Nougat) 增强路径（可选，失败静默回退）
    formulas = _try_marker_extract(parsed.full_text)
    if formulas is not None:
        parsed.formulas = formulas[:limit]
        return parsed

    # 2) 正则主路径
    formulas = _extract_by_regex(parsed.full_text)
    parsed.formulas = formulas[:limit]
    return parsed


# ---------------------------------------------------------------------------
# marker(Nougat) 增强路径（懒加载）
# ---------------------------------------------------------------------------


def _try_marker_extract(text: str) -> list[Formula] | None:
    """尝试使用 marker(Nougat) 提取公式（增强路径）。

    marker 不是项目强依赖，规则如下：
    - 未安装 / 导入失败 -> 静默返回 None，回退正则；
    - 已安装但无"文本 -> 公式"的公开转换入口 -> 返回 None；
    - 调用过程抛任何异常 -> 捕获并返回 None。

    Args:
        text: 论文全文。

    Returns:
        提取到的公式列表；若 marker 不可用则返回 None（表示应走正则路径）。
    """
    try:
        import marker  # noqa: F401  懒加载，未安装时绝不阻塞应用
        from marker import nougat  # noqa: F401  探测 Nougat 能力
    except Exception:
        return None

    # 说明：marker 内置的 Nougat 需要渲染后的 PDF 页面 / 图片作为输入，
    # 对纯文本 full_text 没有公开的"文本 -> 公式"接口。这里做能力探测，
    # 预留扩展点——若 marker 后续提供 text_to_formulas 之类的入口，
    # 可在下方接入，无需改动主流程。
    converter = getattr(marker, "text_to_formulas", None)
    if converter is None:
        return None

    try:
        raw = converter(text)
    except Exception:
        return None

    # 归一化返回结果：字符串按行切分，结构则逐个转换为 Formula
    formulas: list[Formula] = []
    try:
        if isinstance(raw, str):
            for line in raw.splitlines():
                line = line.strip()
                if line:
                    formulas.append(Formula(latex=line, kind="display"))
        else:
            for item in raw:
                formulas.append(Formula(latex=str(item), kind="display"))
    except Exception:
        return None
    return formulas


# ---------------------------------------------------------------------------
# 正则主路径
# ---------------------------------------------------------------------------


def _extract_by_regex(text: str) -> list[Formula]:
    """正则主路径：从全文检测显示 / 内联公式。

    策略：
    1. 依次匹配 \\begin{...} 环境、$$...$$、\\[...\\] 三种显示公式，
       记录其在原文中的起止区间；
    2. 将显示公式区间替换为等长空格（打掩码），使内联正则不会误匹配
       显示公式内部的 "$"；
    3. 在掩码文本上检测 $...$ 内联公式，过滤货币 / 纯数字误报；
    4. 合并两类命中并按原文出现顺序排序，统一填充编号与上下文。
    """
    formulas: list[Formula] = []
    # 显示公式命中：元素为 (start, end, kind, latex, number)
    display_hits: list[tuple[int, int, str, str, str | None]] = []

    # (正则, 内容分组索引)：环境正则在 group(1) 捕获环境名，
    # group(2) 才是公式内容；$$ 与 \[..\] 的内容都在 group(1)。
    for pattern, content_idx in (
        (_ENV_RE, 2),
        (_DISPLAY_DOLLAR_RE, 1),
        (_DISPLAY_BRACKET_RE, 1),
    ):
        for m in pattern.finditer(text):
            start, end = m.span()
            # 与已命中区间重叠则跳过（例如环境内容中出现 $$ 等嵌套）
            if _overlaps(start, end, display_hits):
                continue
            content = m.group(content_idx)
            number = _extract_number(content)
            latex = _clean_latex(content, "display")
            # 编号补充：$$...$$(1) 或 \[...\](1) 等行尾编号
            if number is None:
                number = _extract_tail_number(text, end)
            display_hits.append((start, end, "display", latex, number))

    # 掩码：显示公式替换为等长空格，保持与原文位置一一对应
    masked = list(text)
    for start, end, *_ in display_hits:
        for i in range(start, end):
            masked[i] = " "
    masked_text = "".join(masked)

    # 内联公式：$...$
    inline_hits: list[tuple[int, int, str, str, str | None]] = []
    for m in _INLINE_RE.finditer(masked_text):
        content = m.group(1)
        if not _looks_like_math(content):
            continue
        start, end = m.span()
        latex = _clean_latex(content, "inline")
        inline_hits.append((start, end, "inline", latex, None))

    # 合并并按原文出现顺序排序
    all_hits = display_hits + inline_hits
    all_hits.sort(key=lambda h: h[0])

    for start, end, kind, latex, number in all_hits:
        context = _get_context(text, start, end)
        formulas.append(Formula(latex=latex, kind=kind, number=number, context=context))

    return formulas


# ---------------------------------------------------------------------------
# 辅助工具
# ---------------------------------------------------------------------------


def _overlaps(start: int, end: int, hits: list[tuple[int, int, ...]]) -> bool:
    """判断 [start, end) 是否与已有命中区间重叠。"""
    for s, e, *_ in hits:
        if start < e and s < end:
            return True
    return False


def _extract_number(content: str) -> str | None:
    """从公式内容中提取 \\tag{...} / \\tag(...) 形式的编号。"""
    m = re.search(r"\\tag\{([^}]*)\}", content) or re.search(r"\\tag\(([^)]*)\)", content)
    if m:
        return m.group(1).strip()
    return None


def _extract_tail_number(text: str, end: int) -> str | None:
    """从公式结束位置之后的当前行提取 (1) 形式的行尾编号。

    例如 ``$$ E = mc^2 $$ (1)`` 中的 (1)。
    """
    nl = text.find("\n", end)
    line = text[end:] if nl == -1 else text[end:nl]
    m = re.search(r"\((\d+(?:\.\d+)?[a-zA-Z]?)\)\s*$", line)
    if m:
        return m.group(1)
    return None


def _clean_latex(content: str, kind: str) -> str:
    """清理 LaTeX：剥离空白、移除编号 / 标签命令、规范化符号。

    Args:
        content: 原始公式内容。
        kind: "inline" 或 "display"，内联压平所有空白，显示保留换行。

    Returns:
        清理后的 LaTeX 字符串。
    """
    s = content.strip()
    # 编号与标签已单独提取，从 latex 中移除避免冗余
    s = re.sub(r"\\tag\{[^}]*\}", "", s)
    s = re.sub(r"\\label\{[^}]*\}", "", s)

    if kind == "inline":
        # 内联公式压平为单行
        s = re.sub(r"\s+", " ", s)
    else:
        # 显示公式：行内多余空白折叠，空行压缩，保留有效换行
        s = re.sub(r"[ \t]+", " ", s)
        s = re.sub(r"\n\s*\n+", "\n", s)
    return s.strip()


def _looks_like_math(content: str) -> bool:
    """判断内联 $...$ 内容是否像数学表达式。

    用于过滤货币 / 纯数字 / 单位等误报，例如 "$5"、"$1.5M"、"$10%"。
    """
    s = content.strip()
    if not s:
        return False

    # 纯数字 / 货币 / 带单位百分比形式（5、1.5、5M、5%）不是公式
    if re.fullmatch(r"\d+([.,]\d+)?[A-Za-z%‰]?", s):
        return False

    # 含 LaTeX 命令、花括号、运算 / 数学符号：基本可判定为公式
    has_command_or_op = re.search(r"\\[a-zA-Z]+|[{}^_=+\-*/<>≤≥±×÷∞∑∫∏√≈→←]", s)
    if has_command_or_op:
        return True

    # 含空白但没有任何运算符 / 命令（如 "$5 and ..."）多为误报
    if re.search(r"\s", s):
        return False

    # 单个字母 / 希腊字母变量（x、y 等）也算公式
    if re.search(r"[a-zA-Zα-ωΑ-Ω]", s):
        return True

    return False


def _get_context(text: str, start: int, end: int) -> str:
    """截取公式前后各约 CONTEXT_CHARS 字符作为上下文，并尽量按句截断。

    上下文 = 前文（尽量从句子开头起） + 空格 + 后文（尽量到句子结尾止）。
    后文开头的行尾编号 (1) 属于公式自身，从上下文中剔除。
    """
    before = text[max(0, start - CONTEXT_CHARS):start]
    after = text[end:end + CONTEXT_CHARS]
    before = _trim_to_sentence_start(before)
    after = _trim_to_sentence_end(after)
    # 剔除公式自身编号：$$...$$(1) 中的 (1)
    after = re.sub(r"^\s*\(\d+(?:\.\d+)?[a-zA-Z]?\)\s*", "", after)
    return f"{before} {after}".strip()


def _trim_to_sentence_start(text: str) -> str:
    """从后往前找句子结束符，返回其后的内容（使上下文从句子开头开始）。"""
    t = text.strip()
    if not t:
        return ""
    for i in range(len(t) - 1, -1, -1):
        if t[i] in _SENTENCE_ENDINGS:
            return t[i + 1:].strip()
    return t


def _trim_to_sentence_end(text: str) -> str:
    """从前向后找句子结束符，返回其之前的内容（使上下文到句子结尾截止）。"""
    t = text.strip()
    if not t:
        return ""
    for i, ch in enumerate(t):
        if ch in _SENTENCE_ENDINGS:
            return t[:i + 1].strip()
    return t
