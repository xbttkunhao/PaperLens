"""文本分块模块。

负责：
- 按章节 / 段落边界智能分割文本
- 遵守 token 限制（不同模型可配置：DeepSeek 8K、Claude 200K）
- 保留公式与上下文段落跨块关联
- 生成块元数据（章节名、页码范围、token 数）
"""

from __future__ import annotations

import math
import re

from engine.pdf_parser.extractor import ParsedDocument, TextChunk

# ---------------------------------------------------------------------------
# token 估算
#
# 优先复用 extractor 提供的 count_tokens_approx；若 extractor 尚未实现，
# 则在本模块内部实现等价函数（4 字符 ≈ 1 token），保证接口稳定。
# ---------------------------------------------------------------------------
try:
    from engine.pdf_parser.extractor import count_tokens_approx as _extractor_count_tokens
except ImportError:  # pragma: no cover - 取决于 extractor 是否已提供
    _extractor_count_tokens = None


def count_tokens_approx(text: str) -> int:
    """估算文本 token 数（约 4 字符 ≈ 1 token）。

    空文本返回 0；非空文本至少返回 1，避免出现 0 token 的空块。
    """
    if _extractor_count_tokens is not None:
        return _extractor_count_tokens(text)
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 4))


# 段落分隔：一个或多个空行（含空白行）之间的文本视为一个段落
_PARA_SPLIT_RE = re.compile(r"\n\s*\n")


def _normalize_text(text: str) -> str:
    """统一换行符：将 CRLF / CR / 分页符(\\f) 归一为 LF，便于后续按空行切段。"""
    if not text:
        return ""
    return text.replace("\r\n", "\n").replace("\r", "\n").replace("\f", "\n")


def _split_paragraphs(text: str) -> list[str]:
    """按空行切分段落，并剔除空 / 纯空白段落。"""
    parts = _PARA_SPLIT_RE.split(text)
    return [p.strip() for p in parts if p.strip()]


def _make_chunk(text: str, section: str, page_start: int, page_end: int) -> TextChunk:
    """根据文本与元数据构造 TextChunk，并计算真实 token 数。"""
    return TextChunk(
        text=text,
        section=section,
        page_start=page_start,
        page_end=page_end,
        token_count=count_tokens_approx(text),
    )


def _join_buffer(buffer: list[str], section: str, page_start: int, page_end: int) -> TextChunk:
    """把一组段落用空行拼接成一个 TextChunk。"""
    joined = "\n\n".join(buffer).strip()
    return _make_chunk(joined, section, page_start, page_end)


def _hard_split_text(
    text: str,
    section: str,
    page_start: int,
    page_end: int,
    max_tokens: int,
) -> list[TextChunk]:
    """硬切分一段超长文本（通常是单段落超长）。

    - 以 4 字符 ≈ 1 token 推算单块最大字符数：max_tokens * 4。
    - 优先在空格 / 换行处断开，避免切断单词；无可断点则直接字符硬切。
    - 每次迭代 end 至少比 i 大 1，保证必然收敛、不会无限循环。
    """
    char_limit = max(1, max_tokens * 4)  # 4 字符 ≈ 1 token
    n = len(text)
    i = 0
    chunks: list[TextChunk] = []

    while i < n:
        end = min(i + char_limit, n)
        if end < n:
            # 在本窗口内找尽量靠后的空格 / 换行作为断点
            cut = text.rfind(" ", i, end)
            if cut <= i:
                cut = text.rfind("\n", i, end)
            if cut <= i:
                cut = end  # 无可分割位置，直接硬切
            end = cut
        piece = text[i:end].strip()
        if piece:
            chunks.append(_make_chunk(piece, section, page_start, page_end))
        # 确保推进（防御：理论上 end > i 恒成立，但仍做兜底）
        if end <= i:
            end = i + 1
        i = end

    return chunks


def _split_text_into_chunks(
    text: str,
    section: str,
    page_start: int,
    page_end: int,
    max_tokens: int,
) -> list[TextChunk]:
    """把一个文本单位（章节内容或回退的全文）切分为若干 TextChunk。

    策略：
    1. 整块 token 数在限制内 → 直接生成一个 chunk。
    2. 否则按段落（空行分隔）贪心合并，尽量在段落边界断开。
    3. 单段落本身超长 → 使用 _hard_split_text 硬切，保证收敛。
    """
    text = _normalize_text(text).strip()
    if not text:
        return []

    # 整块在限制内，无需再切
    if count_tokens_approx(text) <= max_tokens:
        return [_make_chunk(text, section, page_start, page_end)]

    paragraphs = _split_paragraphs(text)
    if not paragraphs:  # 防御：文本非空却切不出段落（不应发生）
        return []

    chunks: list[TextChunk] = []
    buffer: list[str] = []  # 待合并的段落
    buffer_tokens = 0

    for para in paragraphs:
        para_tokens = count_tokens_approx(para)

        # 单段落超长：先清空缓冲，再对这段硬切
        if para_tokens > max_tokens:
            if buffer:
                chunks.append(_join_buffer(buffer, section, page_start, page_end))
                buffer, buffer_tokens = [], 0
            chunks.extend(
                _hard_split_text(para, section, page_start, page_end, max_tokens)
            )
            continue

        # 加入当前段落会超过限制 → 先把缓冲段落落为 chunk
        if buffer and buffer_tokens + para_tokens > max_tokens:
            chunks.append(_join_buffer(buffer, section, page_start, page_end))
            buffer, buffer_tokens = [], 0

        buffer.append(para)
        buffer_tokens += para_tokens

    if buffer:
        chunks.append(_join_buffer(buffer, section, page_start, page_end))

    return chunks


def _is_covered(haystack: str, needle: str) -> bool:
    """判断 needle 是否已被 haystack 覆盖（忽略空白差异的子串匹配）。

    用于避免摘要与正文章节重复分块。
    """
    if not needle:
        return True
    h = re.sub(r"\s+", " ", haystack).strip()
    n = re.sub(r"\s+", " ", needle).strip()
    return bool(n) and n in h


def _collect_units(parsed: ParsedDocument) -> list[tuple[str, str, int, int]]:
    """收集 (章节标题, 文本, 起始页, 结束页) 形式的分块单位。

    - 优先使用 parsed.sections（章节为单位）。
    - 章节全部为空但 full_text 有内容时，回退到 full_text。
    - 摘要（abstract）非空且未被任意章节覆盖时，前置为独立单位。
    """
    units: list[tuple[str, str, int, int]] = []

    for sec in parsed.sections or []:
        content = _normalize_text(sec.content).strip()
        if content:
            units.append((sec.heading or "", content, sec.page_start, sec.page_end))

    # 章节缺失 / 内容全为空，但 full_text 有内容 → 回退使用 full_text
    if not units:
        full_text = _normalize_text(parsed.full_text).strip()
        if full_text:
            units.append(("", full_text, 0, 0))

    # 摘要：非空且未被已有单位覆盖时前置（保持阅读顺序）
    abstract = _normalize_text(parsed.abstract).strip()
    if abstract:
        joined = "\n".join(u[1] for u in units)
        if not _is_covered(joined, abstract):
            units.insert(0, ("Abstract", abstract, 0, 0))

    return units


def chunk_text(parsed: ParsedDocument, max_tokens: int = 8000) -> list[TextChunk]:
    """将论文文本切分为 LLM 可处理的分块。

    策略：
    1. 优先以 parsed.sections 为分块单位（每个章节一个 chunk，超长章节再细分）。
    2. 若章节缺失 / 内容为空，回退到 parsed.full_text（或 abstract）按
       固定 token 窗口 + 段落边界分块。
    3. 每块 text 不超过 max_tokens（容差 max_tokens * 1.1）。

    参数：
        parsed: 论文解析结果。
        max_tokens: 单块 token 上限（默认 8000）。

    返回：
        list[TextChunk]：分块列表；空文本 / None 输入返回空列表。
    """
    max_tokens = max(1, int(max_tokens))

    if parsed is None:
        return []

    units = _collect_units(parsed)

    chunks: list[TextChunk] = []
    for heading, content, page_start, page_end in units:
        chunks.extend(
            _split_text_into_chunks(content, heading, page_start, page_end, max_tokens)
        )

    # 防御性兜底：任何超过容差 (max_tokens * 1.1) 的块，硬切一次确保合规。
    # 正常情况下不会触发，仅用于极端字符密度误差下的保险。
    tolerance = int(max_tokens * 1.1)
    final: list[TextChunk] = []
    for c in chunks:
        if c.token_count > tolerance:
            final.extend(
                _hard_split_text(c.text, c.section, c.page_start, c.page_end, max_tokens)
            )
        else:
            final.append(c)

    return final
