"""PDF 核心文本提取（pymupdf）。

负责（Phase 2）：
- 按页提取原始文本，拼接为 full_text
- 提取 PDF 元数据（标题、作者），标题缺失时用第一页文本行回退
- 提取嵌入图片并保存到 data/outputs/{paper_id}/figures/
- 记录页数等元信息，生成 paper_id

主流程 parse_pdf 依次调用 structure / formula / chunker 三个子模块：
- structure.parse_structure  -> 章节 / 图表标题检测
- formula.extract_formulas   -> 公式 -> LaTeX
- chunker.chunk_text         -> 文本分块

单个下游模块失败不影响整体（错误记录在 parsed.metadata 中），
从而保证各模块可由不同 agent 并行开发而不互相阻塞。

注意：marker 相关能力由 structure / formula 模块按需 lazy import，
本文件只依赖 pymupdf，不依赖 marker。
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

# pymupdf 新版本同时提供 `fitz` 与 `pymupdf` 两个导入名，双保险兼容。
try:
    import fitz
except ImportError:  # pragma: no cover - 兼容 `import pymupdf` 的导入名
    try:
        import pymupdf as fitz
    except ImportError:
        fitz = None

from engine.utils.text_utils import normalize_whitespace

# 项目根目录（engine/pdf_parser/extractor.py 的上上级）
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "data" / "outputs"

# 过滤过小的装饰性图片（图标、背景纹理等），单位为像素（宽、高均小于此值则丢弃）
MIN_FIGURE_PIXELS = 48
# 回退标题的最大截断长度
MAX_TITLE_LEN = 200


@dataclass
class Section:
    """论文章节。"""

    heading: str
    level: int = 1
    content: str = ""
    page_start: int = 0
    page_end: int = 0


@dataclass
class Formula:
    """公式（LaTeX 形式）。"""

    latex: str
    kind: str = "display"  # "inline" | "display"
    number: str | None = None
    context: str = ""  # 公式所在段落上下文


@dataclass
class Figure:
    """图。"""

    caption: str = ""
    path: str = ""
    page: int = 0


@dataclass
class Table:
    """表格。"""

    caption: str = ""
    content: str = ""
    page: int = 0


@dataclass
class TextChunk:
    """LLM 输入分块。"""

    text: str
    section: str = ""
    page_start: int = 0
    page_end: int = 0
    token_count: int = 0


@dataclass
class ParsedDocument:
    """论文解析结果。"""

    paper_id: str
    title: str = ""
    authors: list[str] = field(default_factory=list)
    abstract: str = ""
    sections: list[Section] = field(default_factory=list)
    formulas: list[Formula] = field(default_factory=list)
    figures: list[Figure] = field(default_factory=list)
    tables: list[Table] = field(default_factory=list)
    full_text: str = ""
    chunks: list[TextChunk] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        """序列化为可 JSON 序列化的字典。"""
        return {
            "paper_id": self.paper_id,
            "title": self.title,
            "authors": self.authors,
            "abstract": self.abstract,
            "sections": [
                {
                    "heading": s.heading,
                    "level": s.level,
                    "content": s.content,
                    "page_start": s.page_start,
                    "page_end": s.page_end,
                }
                for s in self.sections
            ],
            "formulas": [
                {"latex": f.latex, "kind": f.kind, "number": f.number, "context": f.context}
                for f in self.formulas
            ],
            "figures": [{"caption": f.caption, "path": f.path, "page": f.page} for f in self.figures],
            "tables": [{"caption": t.caption, "content": t.content, "page": t.page} for t in self.tables],
            "full_text": self.full_text,
            "chunks": [
                {
                    "text": c.text,
                    "section": c.section,
                    "page_start": c.page_start,
                    "page_end": c.page_end,
                    "token_count": c.token_count,
                }
                for c in self.chunks
            ],
            "metadata": self.metadata,
        }


def count_tokens_approx(text: str) -> int:
    """粗略估算文本 token 数（约 4 个字符 ≈ 1 token）。

    供分块模块（chunker）按 token 限制切分文本使用；作为统一估算入口，
    后续如需换用更精确的 tokenizer 只改此处即可。
    """
    if not text:
        return 0
    # (len + 3) // 4 为向上取整，避免低估 token 数导致分块超限
    return max(1, (len(text) + 3) // 4)


# ---------------------------------------------------------------------------
# 跨模块导入：放在数据类与 count_tokens_approx 定义之后，
# 避免 structure/formula/chunker 反向导入 `ParsedDocument` /
# `count_tokens_approx` 时产生循环导入（此时所需符号已定义完成）。
# 三个模块由其他 agent 并行开发，当前可能只抛 NotImplementedError，
# 统一在 parse_pdf 中以 try/except 容错。
# ---------------------------------------------------------------------------
from engine.pdf_parser.structure import parse_structure
from engine.pdf_parser.formula import extract_formulas
from engine.pdf_parser.chunker import chunk_text


def _generate_paper_id(file_path: Path | None = None) -> str:
    """生成论文 ID：时间戳 + 随机后缀，保证唯一且便于追溯。"""
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{ts}_{uuid.uuid4().hex[:8]}"


def _safe_dirname(paper_id: str) -> str:
    """将 paper_id 转换为安全的目录名（去掉路径分隔符等危险字符）。"""
    safe = re.sub(r"[^A-Za-z0-9_\-.]", "_", paper_id)
    return safe or "unnamed"


def _parse_authors(author_str: str) -> list[str]:
    """解析 PDF 元数据中的作者字段。

    PDF 元数据的 author 通常是单个字符串，多个作者可能以逗号 / 分号分隔，
    这里做一次拆分为列表并去重。
    """
    if not author_str:
        return []
    authors: list[str] = []
    for part in re.split(r"[;,；，]", author_str):
        part = normalize_whitespace(part)
        if part and part not in authors:
            authors.append(part)
    return authors


def _fallback_title(page_texts: list[str]) -> str:
    """回退标题：取第一页第一个非空文本行（通常为论文标题）。"""
    if not page_texts:
        return ""
    for line in page_texts[0].splitlines():
        line = normalize_whitespace(line)
        if len(line) >= 3:  # 跳过页码、空白等无意义短行
            return line[:MAX_TITLE_LEN]
    return ""


def _extract_images(doc: Any, page: Any, page_num: int, parsed: ParsedDocument) -> None:
    """提取页面中的嵌入图片并保存到 data/outputs/{paper_id}/figures/。

    策略（尽量简单可靠）：
    - 用 page.get_images(full=True) 拿到所有嵌入图片的引用信息
    - 同一 xref 的图片只保存一次（避免重复引用造成冗余）
    - 过滤过小的装饰性图片（小于 MIN_FIGURE_PIXELS）
    - 单张图片失败只记录 warning，不阻塞整体解析
    """
    if fitz is None:
        return

    figures_dir = DEFAULT_OUTPUT_DIR / _safe_dirname(parsed.paper_id) / "figures"
    figures_dir.mkdir(parents=True, exist_ok=True)

    seen_xrefs: set[int] = set()
    img_list = page.get_images(full=True) or []
    for idx, img in enumerate(img_list):
        xref = int(img[0])
        width, height = int(img[2]), int(img[3])

        # 过滤过小的装饰性图片
        if width < MIN_FIGURE_PIXELS or height < MIN_FIGURE_PIXELS:
            continue
        # 同一 xref 去重
        if xref in seen_xrefs:
            continue
        seen_xrefs.add(xref)

        try:
            pix = fitz.Pixmap(doc, xref)
        except Exception as e:  # noqa: BLE001 - 单张图片失败不致命
            parsed.metadata.setdefault("figure_warnings", []).append(
                f"page{page_num + 1} xref{xref} 创建 Pixmap 失败: {e}"
            )
            continue

        try:
            # CMYK（n - alpha > 3）或带透明通道的图片统一转为 RGB，保证 PNG 可正常展示
            if pix.n - pix.alpha > 3 or pix.alpha:
                pix = fitz.Pixmap(fitz.csRGB, pix)
            fname = f"page{page_num + 1}_img{idx + 1}_x{xref}.png"
            out_path = figures_dir / fname
            pix.save(str(out_path))
            parsed.figures.append(Figure(caption="", path=str(out_path), page=page_num + 1))
        except Exception as e:  # noqa: BLE001
            parsed.metadata.setdefault("figure_warnings", []).append(
                f"page{page_num + 1} xref{xref} 保存失败: {e}"
            )
        finally:
            pix = None  # 释放 Pixmap 占用的内存


def _extract_raw(file_path: str | Path, paper_id: str | None = None) -> ParsedDocument:
    """用 pymupdf 提取论文原始内容，返回基础 ParsedDocument。

    - 逐页调用 page.get_text("text") 提取文本，拼接为 full_text
    - 从 doc.metadata 提取 title / authors，标题缺失时用第一页文本行回退
    - 提取嵌入图片保存到 data/outputs/{paper_id}/figures/
    - 记录页数到 parsed.metadata["pages"]
    - paper_id 未提供时自动生成
    """
    file_path = Path(file_path)
    if not file_path.exists():
        raise FileNotFoundError(f"PDF 文件不存在: {file_path}")
    if not file_path.is_file():
        raise ValueError(f"路径不是文件: {file_path}")
    if fitz is None:
        raise ImportError("pymupdf (fitz) 未安装，请先安装 pymupdf 后再解析 PDF。")

    pid = paper_id or _generate_paper_id(file_path)
    parsed = ParsedDocument(paper_id=pid)
    parsed.metadata["source_file"] = str(file_path)

    try:
        doc = fitz.open(str(file_path))
    except Exception as e:  # noqa: BLE001 - 统一转换为带上下文的 ValueError
        raise ValueError(f"无法打开 PDF 文件 {file_path}: {e}") from e

    page_texts: list[str] = []
    with doc:
        parsed.metadata["pages"] = doc.page_count

        # 元数据：标题与作者
        meta = doc.metadata or {}
        parsed.metadata["pdf_metadata"] = {k: v for k, v in meta.items() if v}
        parsed.title = normalize_whitespace(meta.get("title") or "")
        parsed.authors = _parse_authors(meta.get("author") or "")

        for page_num, page in enumerate(doc):
            text = page.get_text("text") or ""
            page_texts.append(text)
            # 图片提取：容错，失败不影响文本提取
            try:
                _extract_images(doc, page, page_num, parsed)
            except Exception as e:  # noqa: BLE001
                parsed.metadata["figure_error"] = f"{type(e).__name__}: {e}"

    # 拼接全文：过滤掉无文本的页，避免纯空白页污染 full_text
    parsed.full_text = "\n\n".join(t for t in page_texts if t.strip())

    # 标题回退：PDF 元数据中无标题时，用第一页首个非空文本行
    if not parsed.title:
        parsed.title = _fallback_title(page_texts)

    return parsed


def parse_pdf(file_path: str | Path, paper_id: str | None = None) -> ParsedDocument:
    """解析 PDF 文件为 ParsedDocument。

    主流程：
    1. `_extract_raw` 用 pymupdf 提取原始文本 / 元数据 / 图片
    2. `parse_structure` 结构解析（章节、图表标题等）
    3. `extract_formulas` 公式提取
    4. `chunk_text` 文本分块

    单个下游模块失败不影响整体，错误记录在 parsed.metadata["{模块}_error"]，
    以兼容各模块（structure / formula / chunker）由不同 agent 并行开发、
    暂时尚未实现（抛 NotImplementedError）的情况。
    """
    parsed = _extract_raw(file_path, paper_id)

    try:
        parsed = parse_structure(str(file_path), parsed)
    except Exception as e:  # noqa: BLE001 - 模块失败不阻塞整体
        parsed.metadata["structure_error"] = f"{type(e).__name__}: {e}"

    try:
        parsed = extract_formulas(parsed)
    except Exception as e:  # noqa: BLE001
        parsed.metadata["formula_error"] = f"{type(e).__name__}: {e}"

    try:
        parsed.chunks = chunk_text(parsed)
    except Exception as e:  # noqa: BLE001
        parsed.metadata["chunk_error"] = f"{type(e).__name__}: {e}"

    return parsed
