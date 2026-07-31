"""PDF 结构解析：论文章节检测（Phase 2）。

实现 ``parse_structure(file_path, parsed) -> ParsedDocument``：

- 主路径（启发式）：基于“章节关键词 + 编号前缀 + 行特征”的正则识别章节标题，
  按标题将全文切分为 Section 列表，并计算每节的 page_start / page_end。
  兼容 IEEE（罗马数字 + 字母小节）、NeurIPS / arXiv（阿拉伯数字 + 点分小节）、
  全大写标题、中英文标题等常见格式。
- 增强路径（marker 懒加载）：marker 可用时优先使用其 Markdown 输出的 ``#`` 标题
  做更精确的解析；marker 未安装（依赖 PyTorch，约 2GB）时静默回退到启发式，
  绝不在未安装时抛错。
- Abstract / 摘要：单独提取到 ``parsed.abstract``，并从 sections 中移除
  （摘要作为独立字段，避免在章节列表中重复）。
- 边界情况：
  - ``parsed.full_text`` 为空 -> sections 置为空列表（不报错）；
  - 文本中检测不到任何标题 -> 全文作为单一 Section。
"""

from __future__ import annotations

import bisect
import os
import re

from engine.pdf_parser.extractor import ParsedDocument, Section

# ---------------------------------------------------------------------------
# 常量：章节关键词、非章节标签、正则
# ---------------------------------------------------------------------------

# 英文常见论文章节关键词（越长越靠前，前缀匹配更精确）
_EN_SECTION_KEYWORDS = [
    # 前置章节
    "abstract",
    "introduction",
    "introduction and related work",
    "introduction and background",
    "background",
    "background and related work",
    "background and motivation",
    "related work",
    "related works",
    "related literature",
    "preliminaries",
    "preliminary",
    "preliminary knowledge",
    "preliminaries and notation",
    "notations",
    "notation",
    "overview",
    "motivation",
    "problem statement",
    "problem formulation",
    "problem definition",
    "problem setup",
    "formulation",
    "setup",
    # 方法 / 模型
    "method",
    "methods",
    "methodology",
    "proposed method",
    "proposed approach",
    "proposed framework",
    "proposed model",
    "proposed architecture",
    "our method",
    "our approach",
    "our model",
    "our framework",
    "approach",
    "model",
    "model architecture",
    "architecture",
    "framework",
    "system",
    "system design",
    "system overview",
    "implementation",
    "implementation details",
    "training",
    "training details",
    "training procedure",
    "training setup",
    "optimization",
    "inference",
    # 实验 / 结果
    "experiments",
    "experiment",
    "experimental setup",
    "experimental settings",
    "experimental results",
    "experimental evaluation",
    "experimental design",
    "evaluation",
    "evaluations",
    "evaluation setup",
    "benchmark",
    "benchmarks",
    "datasets",
    "dataset",
    "data",
    "ablation study",
    "ablation studies",
    "ablation",
    "results",
    "result",
    "results and discussion",
    "analysis",
    "comparison",
    "comparison study",
    "case study",
    "case studies",
    "performance evaluation",
    "performance analysis",
    "quantitative results",
    "qualitative results",
    # 讨论 / 结论
    "discussion",
    "conclusion",
    "conclusions",
    "concluding remarks",
    "summary",
    "future work",
    "future directions",
    "future research",
    "limitations",
    "threats to validity",
    # 其他
    "references",
    "bibliography",
    "acknowledgment",
    "acknowledgments",
    "acknowledgement",
    "acknowledgements",
    "appendix",
    "appendices",
    "supplementary material",
    "supplementary materials",
    "supplementary",
    "supplemental material",
    "supplemental materials",
]

# 中文常见论文章节关键词（注意：中文标题通常不空格，主要靠精确匹配 + 编号泛化匹配）
_ZH_SECTION_KEYWORDS = [
    "摘要",
    "引言",
    "介绍",
    "前言",
    "绪论",
    "相关工作",
    "研究背景",
    "背景",
    "背景知识",
    "预备知识",
    "基本概念",
    "符号说明",
    "问题定义",
    "问题表述",
    "问题建模",
    "问题描述",
    "方法",
    "研究方法",
    "本文方法",
    "所提方法",
    "提出的方法",
    "方法概述",
    "总体方法",
    "模型",
    "模型架构",
    "系统",
    "系统设计",
    "框架",
    "架构",
    "实现",
    "实现细节",
    "训练",
    "训练细节",
    "优化",
    "推理",
    "实验",
    "实验设置",
    "实验设计",
    "实验方法",
    "实验环境",
    "实验配置",
    "实验结果",
    "实验分析",
    "实验评估",
    "实验对比",
    "评估",
    "评价",
    "基准",
    "基准测试",
    "数据集",
    "数据",
    "结果",
    "结果分析",
    "结果讨论",
    "性能分析",
    "性能评估",
    "对比实验",
    "消融实验",
    "消融研究",
    "案例分析",
    "分析",
    "讨论",
    "结论",
    "总结",
    "工作总结",
    "未来工作",
    "未来研究方向",
    "局限性",
    "不足",
    "参考文献",
    "致谢",
    "附录",
    "补充材料",
    "补充内容",
]

# 合并所有关键词，按长度降序排列（保证最长匹配优先，虽然任意命中即返回，仍更清晰）
_ALL_KEYWORDS: list[str] = sorted(
    set(_EN_SECTION_KEYWORDS + _ZH_SECTION_KEYWORDS),
    key=len,
    reverse=True,
)

# 这些是“标签行”而非章节标题（如 IEEE 的 Index Terms），命中后应跳过
_NON_SECTION_LABELS = {
    "index terms",
    "indexing terms",
    "keywords",
    "key words",
    "subject terms",
    "category and subject descriptors",
}

# 图表/算法/公式标题前缀，命中后不作为章节标题（它们不是论文正文章节）
_CAPTION_LABELS = {
    "figure",
    "fig",
    "figs",
    "figures",
    "table",
    "tables",
    "algorithm",
    "algorithms",
    "equation",
    "equations",
    "listing",
    "listings",
}

# 标题中可忽略的虚词（用于 Title Case 判断）
_IGNORED_TITLE_WORDS = {
    "a", "an", "the", "of", "and", "or", "in", "on", "for", "to", "with",
    "at", "by", "from", "over", "under", "as", "vs", "via", "between",
}

# 编号前缀：如 "1 " / "3.1 " / "I. " / "A. " / "(1) " / "[1] "
_HEADING_NUM_RE = re.compile(
    r"^\s*((?:[\(\[])?(?:\d{1,2}(?:\.\d{1,2})*|[IVXivx]{1,4}|[A-Ha-h])[\)\]]?\.?)\s+"
)

# 句子结尾标点（用于区分“标题”与“正文句子”）
_SENTENCE_END_RE = re.compile(r"[.!?。！？,，;；]$")

# 无分页符（\x0c）时，估算每页字符数（学术双栏页面密度）
_AVG_CHARS_PER_PAGE = 3500

# 文档前置信息（标题 / 作者 / 单位）所在行数，这些行内的非关键词标题（如全大写）多半是
# 论文标题或作者单位，而不是真正的章节标题，应跳过
_FRONT_MATTER_LINES = 12

# ---------------------------------------------------------------------------
# 基础工具函数
# ---------------------------------------------------------------------------

# count_tokens_approx 为 extractor 中“若存在”的辅助函数（当前 extractor 未提供）。
# 这里防御性导入：缺失时置为 None，后续仅作为预留扩展点，不影响主逻辑。
try:  # pragma: no cover - 依赖引擎可选符号
    from engine.pdf_parser.extractor import count_tokens_approx  # type: ignore
except ImportError:
    count_tokens_approx = None  # type: ignore


def _split_lines(text: str) -> list[tuple[str, int, int]]:
    """按行切分文本，返回 (行文本, 行起始偏移, 行结束偏移)。

    偏移量基于原始字符串，用于后续页码映射。保留空行。
    """
    lines: list[tuple[str, int, int]] = []
    n = len(text)
    start = 0
    while start <= n:
        nl = text.find("\n", start)
        if nl == -1:
            lines.append((text[start:], start, n))
            break
        lines.append((text[start:nl], start, nl))
        start = nl + 1
    return lines


def _compute_page_starts(text: str, parsed: ParsedDocument) -> list[int]:
    """返回每个页面的起始字符偏移列表（第 1 页起始于偏移 0）。

    优先使用换页符 ``\\x0c``（pymupdf 的分页标记）；若不存在，则依据元数据中的
    页数或每页平均字符数估算。
    """
    if "\x0c" in text:
        starts = [0]
        for i, ch in enumerate(text):
            if ch == "\x0c":
                starts.append(i + 1)
        return starts

    total = len(text)
    # 尝试从元数据读取页数
    num_pages = parsed.metadata.get("num_pages") or parsed.metadata.get("page_count")
    try:
        num_pages = int(num_pages)
    except (TypeError, ValueError):
        num_pages = 0

    if num_pages and total > 0:
        avg = max(1.0, total / num_pages)
    else:
        avg = float(_AVG_CHARS_PER_PAGE)

    starts = [0]
    pos = int(avg)
    while pos < total:
        starts.append(pos)
        pos += int(avg)
    return starts


def _page_at(page_starts: list[int], offset: int) -> int:
    """返回某个字符偏移所在页码（1 起始）。"""
    return bisect.bisect_right(page_starts, offset)


def _looks_like_sentence(text: str) -> bool:
    """粗略判断一段文本是否以句子结尾标点收尾（标题一般不以句号/问号收尾）。"""
    return bool(_SENTENCE_END_RE.search(text))


def _is_title_cased(text: str) -> bool:
    """粗略判断文本是否为标题风格（Title Case 或全大写）。"""
    if not text:
        return False
    if text.isupper():
        return True
    # 整段全小写 -> 不是标题
    if text == text.lower():
        return False
    words = re.findall(r"[A-Za-z]+", text)
    significant = 0
    cap_count = 0
    for w in words:
        if w.lower() in _IGNORED_TITLE_WORDS:
            continue
        significant += 1
        if w[0].isupper():
            cap_count += 1
    if significant == 0:
        return False
    return cap_count / significant >= 0.5


def _heading_level_from_number(num: str) -> int:
    """根据编号文本推断章节层级。

    - "1" / "I" / "A"            -> 1
    - "1.1" / "3.2"              -> 2
    - "1.1.2" 及以上点分小节      -> 3
    """
    if not num:
        return 1
    n = re.sub(r"[\(\[\]\)]", "", num).rstrip(".")
    if re.fullmatch(r"\d+(\.\d+)+", n):
        return min(n.count(".") + 1, 3)
    if re.fullmatch(r"[A-Ha-h]", n):
        return 2
    return 1


# ---------------------------------------------------------------------------
# 标题识别
# ---------------------------------------------------------------------------

def _match_keyword(norm_low: str, norm_title: str, title: str) -> bool:
    """判断规范化小写标题是否命中章节关键词。

    - 精确匹配（如 "Method"、"摘要"）最可靠，直接命中。
    - 前缀匹配（如 "Methodology and Results"）要求剩余部分较短（<=3 词）或
      呈现 Title Case，且不以句子结尾标点收尾，以减少正文误判。
    """
    for kw in _ALL_KEYWORDS:
        if norm_low == kw:
            # 精确命中关键词，但若以句号/问号等句子收尾标点结尾，多半是正文句子
            # （如 "Results."）而非章节标题
            if _looks_like_sentence(title):
                continue
            return True
        # 前缀匹配仅适用于英文（含空格分隔）；中文标题通常不空格，走精确匹配
        if not norm_low.startswith(kw + " "):
            continue
        if _looks_like_sentence(title):
            continue
        remainder = norm_title[len(kw):].strip()
        if not remainder:
            return True
        remainder_words = re.findall(r"[A-Za-z]{2,}", remainder)
        is_short = len(remainder_words) <= 3
        is_title_case = _is_title_cased(norm_title)
        if (is_short or is_title_case) and len(norm_title) <= len(kw) + 50:
            return True
    return False


def _match_heading(line: str) -> tuple[str, int, str] | None:
    """判断一行是否为章节标题。

    返回 ``(clean_heading, level, kind)``：
    - ``clean_heading``：去掉编号前缀、整理空白后的标题文本；
    - ``level``：1 = 一级标题，2 = 二级标题，3 = 三级标题；
    - ``kind``：'keyword'（关键词命中）/ 'number'（编号泛化）/ 'caps'（全大写）
      / 'markdown' / 'latex'。
    不是标题则返回 None。
    """
    s = line.strip()
    if not s:
        return None

    # 跳过 Markdown 表格行（如 "| CNN | 84.9 | 83.7 | 38 |"），它们不是章节标题
    if s.startswith("|") or s.count("|") >= 2:
        return None
    # 跳过数字占比过高的行（表格数据 / 页码），数字占比 > 30% 时不像标题
    if sum(1 for ch in s if ch.isdigit()) / max(len(s), 1) > 0.3:
        return None

    # Markdown 标题（marker / 手工文本可能带有 #）
    m = re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", s)
    if m:
        return m.group(2).strip(), min(len(m.group(1)), 3), "markdown"

    # LaTeX 章节命令（若 full_text 恰好是源码）
    m = re.match(r"^\\(section|subsection|subsubsection)\*?\{([^}]+)\}\s*$", s)
    if m:
        level = {"section": 1, "subsection": 2, "subsubsection": 3}[m.group(1)]
        return m.group(2).strip(), level, "latex"

    # 编号前缀
    m = _HEADING_NUM_RE.match(s)
    num_prefix: str | None = None
    raw_title = s
    if m:
        num_prefix = m.group(1).strip()
        raw_title = s[m.end():].strip()

    # 去掉标题尾部装饰符（冒号、短横线等）；句点保留，用于句子判定
    title = re.sub(r"[\s:：\-–—]+$", "", raw_title).strip()
    if not title:
        return None

    level = _heading_level_from_number(num_prefix) if num_prefix else 1

    # 规范化：折叠空白、去掉尾部句点（"Introduction." -> "Introduction"）
    norm_low = re.sub(r"\s+", " ", title.lower()).strip().rstrip(".。")
    norm_title = re.sub(r"\s+", " ", title).strip().rstrip(".。")

    # 跳过非章节标签（如 Index Terms / Keywords）
    if norm_low in _NON_SECTION_LABELS:
        return None
    # 跳过图表/算法标题（如 "Figure 1"、"Table I"），除非其本身命中章节关键词
    if norm_low in _CAPTION_LABELS or norm_low.startswith(tuple(k + " " for k in _CAPTION_LABELS)):
        return None

    # 1) 关键词命中（最可靠）
    if _match_keyword(norm_low, norm_title, title):
        if len(norm_title) <= 90:
            return norm_title, level, "keyword"

    # 括号编号（[1]、(1)）通常是参考文献 / 列表编号，仅当命中关键词时才视为标题
    if num_prefix and re.fullmatch(r"[\(\[]\s*\d{1,3}\s*[\)\]]", num_prefix):
        return None

    # 2) 编号 + 短标题 + 非句子 -> 泛化标题（如 "3. Model Architecture"）
    if num_prefix:
        if len(norm_title) <= 60 and not _looks_like_sentence(title):
            return norm_title, level, "number"

    # 3) 全大写短标题（如 "EXPERIMENTS"）
    if len(norm_title) <= 60 and title.isupper() and re.search(r"[A-Za-z]{3,}", title):
        return norm_title, level, "caps"

    return None


# ---------------------------------------------------------------------------
# 章节构建
# ---------------------------------------------------------------------------

def _build_sections(
    headings: list[tuple[str, int, int, int, str]],
    lines: list[tuple[str, int, int]],
    page_starts: list[int],
) -> list[Section]:
    """根据检测到的标题行切分文本为 Section 列表。

    headings 元素：(标题文本, 行索引, 层级, 页码, 匹配类型)。
    内容为当前标题下一行起、至下一标题前一行止（最后一个标题到文件末尾）。
    """
    sections: list[Section] = []
    n = len(headings)
    for i, (heading, line_idx, level, page_start, _kind) in enumerate(headings):
        start = line_idx + 1
        end = headings[i + 1][1] if i + 1 < n else len(lines)

        parts: list[str] = []
        page_end = page_start
        for li in range(start, end):
            raw, off, _ = lines[li]
            parts.append(raw.rstrip())
            if raw.strip():
                # 取最后一个非空内容行的页码作为本节结束页
                page_end = _page_at(page_starts, off)

        content = "\n".join(parts).strip()
        if not content:
            # 空内容的多为误判标题（如图表标题、孤立全大写行）。
            # 但父章节（其后紧跟更深层子标题，如 IEEE 的 "II. METHOD" 后直接是
            # "A. Overview"）允许无正文内容，应保留。
            is_parent = (i + 1 < n) and (headings[i + 1][2] > level)
            if not is_parent:
                continue

        sections.append(
            Section(
                heading=heading,
                level=level,
                content=content,
                page_start=page_start,
                page_end=page_end,
            )
        )
    return sections


def _extract_abstract(sections: list[Section], parsed: ParsedDocument) -> None:
    """从 sections 中查找 Abstract / 摘要 并写入 parsed.abstract。

    命中后将该章节从 sections 中移除（摘要作为独立字段，避免后续处理重复）。
    """
    for i, sec in enumerate(sections):
        norm = re.sub(r"[^a-zA-Z一-鿿]", "", sec.heading.lower())
        if norm in ("abstract", "摘要"):
            parsed.abstract = sec.content.strip()
            del sections[i]
            return


# ---------------------------------------------------------------------------
# marker 增强路径（懒加载）
# ---------------------------------------------------------------------------

def _sections_from_markdown(md: str) -> list[Section]:
    """从 marker 生成的 Markdown 中按 ``#`` 标题提取章节。

    页码信息暂不可得，page_start / page_end 置为 0。
    """
    sections: list[Section] = []
    current_heading: str | None = None
    current_level = 1
    current_content: list[str] = []

    for line in md.splitlines():
        m = re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", line)
        if m:
            if current_heading is not None:
                sections.append(
                    Section(
                        heading=current_heading,
                        level=current_level,
                        content="\n".join(current_content).strip(),
                        page_start=0,
                        page_end=0,
                    )
                )
            current_heading = m.group(2).strip()
            current_level = min(len(m.group(1)), 3)
            current_content = []
        elif current_heading is not None:
            current_content.append(line)

    if current_heading is not None:
        sections.append(
            Section(
                heading=current_heading,
                level=current_level,
                content="\n".join(current_content).strip(),
                page_start=0,
                page_end=0,
            )
        )
    return sections


def _try_marker_sections(file_path: str) -> list[Section] | None:
    """尝试使用 marker 解析 PDF 为 Markdown 并提取章节（增强路径）。

    marker 依赖 PyTorch（约 2GB），多数环境未安装。这里 lazy import：
    任何导入或运行异常都静默返回 None，回退到启发式解析，绝不向外抛错。
    """
    if not file_path or not os.path.isfile(file_path):
        return None
    try:
        from marker.converters.pdf import PdfConverter
        from marker.models import create_model_dict
        from marker.output import text_from_rendered

        converter = PdfConverter(artifact_dict=create_model_dict())
        rendered = converter(file_path)
        markdown, _, _ = text_from_rendered(rendered)
    except Exception:
        return None

    if not markdown or not markdown.strip():
        return None
    sections = _sections_from_markdown(markdown)
    return sections if sections else None


# ---------------------------------------------------------------------------
# 公开入口
# ---------------------------------------------------------------------------

def parse_structure(file_path: str, parsed: ParsedDocument) -> ParsedDocument:
    """检测论文章节，填充 ``parsed.sections``，并提取 ``parsed.abstract``。

    策略：
    1. marker 懒加载（增强路径）：marker 可用时用其 Markdown 输出的 ``#`` 标题解析；
       不可用（未安装 / 运行失败）时静默回退到启发式。
    2. 启发式（主路径）：正则识别章节标题（关键词 + 编号 + 行特征），按标题切分文本，
       计算每节的 page_start / page_end。

    边界情况：
    - ``parsed.full_text`` 为空 -> ``parsed.sections`` 置空列表，不报错。
    - 文本无任何标题 -> 全文作为单一 Section。
    - Abstract / 摘要 -> 单独提取到 ``parsed.abstract``，并从 sections 移除。

    返回更新后的 ParsedDocument。
    """
    # 1) marker 增强路径
    marker_sections = _try_marker_sections(file_path)
    if marker_sections is not None:
        _extract_abstract(marker_sections, parsed)
        parsed.sections = marker_sections
        parsed.metadata["structure_method"] = "marker"
        parsed.metadata["num_sections"] = len(marker_sections)
        return parsed

    # 2) 启发式主路径
    text = parsed.full_text or ""
    if not text.strip():
        parsed.sections = []
        parsed.metadata["structure_method"] = "none"
        parsed.metadata["num_sections"] = 0
        return parsed

    # 页码基于原始文本中的换页符 \x0c 计算；行切分使用 \x0c -> \n 的规范化文本
    # （1:1 替换，偏移量不变，避免换页符出现在标题行首导致页码偏移一页）。
    page_starts = _compute_page_starts(text, parsed)
    norm_text = text.replace("\x0c", "\n")
    lines = _split_lines(norm_text)

    # 检测所有标题行
    headings: list[tuple[str, int, int, int, str]] = []
    for idx, (raw, off, _end) in enumerate(lines):
        stripped = raw.strip()
        if not stripped:
            continue
        matched = _match_heading(stripped)
        if not matched:
            continue
        heading, level, kind = matched
        # 前置信息（标题 / 作者 / 单位）区域内的非关键词标题多半是误判，跳过
        if idx < _FRONT_MATTER_LINES and kind not in ("keyword", "markdown", "latex"):
            continue
        page = _page_at(page_starts, off)
        headings.append((heading, idx, level, page, kind))

    if not headings:
        # 无标题：全文作为单一 Section
        last_page = _page_at(page_starts, max(0, len(norm_text) - 1)) if norm_text else 1
        parsed.sections = [
            Section(
                heading="",
                level=1,
                content=norm_text.strip(),
                page_start=1,
                page_end=last_page,
            )
        ]
        parsed.metadata["structure_method"] = "heuristic-single"
        parsed.metadata["num_sections"] = 1
        return parsed

    # 按标题切分为 Section 列表
    sections = _build_sections(headings, lines, page_starts)
    _extract_abstract(sections, parsed)

    parsed.sections = sections
    parsed.metadata["structure_method"] = "heuristic"
    parsed.metadata["num_sections"] = len(sections)
    return parsed


__all__ = ["parse_structure"]
