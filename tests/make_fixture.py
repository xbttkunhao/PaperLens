"""生成测试用合成学术论文 PDF（fixture）。

用法：
    python tests/make_fixture.py [输出路径]

默认输出到 data/fixtures/sample_paper.pdf。
生成一个模拟真实学术论文的 3 页 PDF：标题/作者/摘要/5 个章节/公式/表格，
供 tests/test_pdf_parser.py 使用（该文件被 .gitignore 忽略，需在本机生成）。
"""

from __future__ import annotations

import sys
from pathlib import Path

import pymupdf

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "fixtures" / "sample_paper.pdf"

# 模拟论文内容（换行拆开标题，模拟真实 PDF 布局）
PAGE1_CONTENT = [
    (24, "Attention Is All You Need: A Deep Learning"),
    (12, "Approach to Natural Language Processing"),
    (11, "John Doe, Jane Smith, and Alan Turing"),
    (10, "Department of Computer Science, Example University; Institute of Machine"),
    (10, "Learning, Research Lab"),
    (14, "Abstract"),
    (11, "This paper presents a novel deep learning architecture for natural language"),
    (11, "processing tasks. We propose an attention-based mechanism that captures"),
    (11, "long-range dependencies without recurrent structures, achieving state-of-the-art"),
    (11, "performance on multiple benchmarks while requiring less computation."),
    (14, "1 Introduction"),
    (11, "Recent advances in deep learning have revolutionized natural language processing."),
    (11, "However, traditional recurrent neural networks struggle with long sequences and"),
    (11, "parallelization. In this work, we address these limitations."),
    (11, "The core idea is to replace recurrence with attention. Our contributions are:"),
    (11, "1. A scalable attention mechanism; 2. A parallelizable architecture;"),
    (11, "3. Strong empirical results across diverse tasks."),
    (14, "2 Related Work"),
    (11, "Early work on sequence modeling used RNNs and LSTMs. Recent approaches"),
    (11, "incorporate attention to improve long-range modeling. Our work differs by"),
    (11, "eliminating recurrence entirely."),
]

PAGE2_CONTENT = [
    (14, "3 Method"),
    (11, "We define our model formally. The key formula for attention is:"),
    (12, "$$y = Wx + b$$"),
    (11, "where W is the weight matrix and b is the bias term. The loss function"),
    (11, "for training is the mean squared error:"),
    (12, r"\begin{equation} L = \frac{1}{n}\sum_{i=1}^{n}(y_i - \hat{y}_i)^2 \end{equation}"),
    (11, "The predicted output is computed via a non-linear activation:"),
    (12, r"\begin{equation} \hat{y} = \sigma(Wx + b) \end{equation}"),
    (11, "Table 1 shows the model performance on standard benchmarks."),
    (10, "| Model | BLEU | ROUGE | Time (s) |"),
    (10, "|-------|------|-------|----------|"),
    (10, "| CNN | 84.9 | 83.7 | 38 |"),
    (10, "| Transformer | 91.2 | 90.5 | 12 |"),
]

PAGE3_CONTENT = [
    (14, "4 Experiments"),
    (11, "We evaluate our model on machine translation and text classification."),
    (11, "Results show consistent improvements over strong baselines."),
    (14, "5 Conclusion"),
    (11, "We presented a fully attention-based architecture that achieves"),
    (11, "competitive results with better efficiency. Future work includes"),
    (11, "scaling to longer contexts and multimodal inputs."),
    (14, "References"),
    (11, "[1] Vaswani et al. Attention Is All You Need. NeurIPS 2017."),
    (11, "[2] Bahdanau et al. Neural Machine Translation by Jointly Learning to Align."),
]


def _fill_page(page, content: list[tuple[int, str]], start_y: int = 72) -> None:
    """逐行写入文本，行距约 16pt。"""
    y = start_y
    for fontsize, text in content:
        page.insert_text((72, y), text, fontsize=fontsize)
        y += max(16, fontsize + 5)


def make_fixture(output_path: str | Path | None = None) -> Path:
    """生成 fixture PDF 并返回路径。"""
    out = Path(output_path) if output_path else DEFAULT_OUTPUT
    out.parent.mkdir(parents=True, exist_ok=True)

    doc = pymupdf.open()
    for content in (PAGE1_CONTENT, PAGE2_CONTENT, PAGE3_CONTENT):
        page = doc.new_page(width=595, height=842)  # A4
        _fill_page(page, content)
    doc.save(str(out))
    doc.close()
    print(f"fixture 已生成: {out}")
    return out


if __name__ == "__main__":
    make_fixture(sys.argv[1] if len(sys.argv) > 1 else None)
