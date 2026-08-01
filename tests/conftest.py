"""pytest 共享 fixture 与配置。"""

import sys
from pathlib import Path

# 确保项目根目录在 sys.path 中
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pytest


@pytest.fixture(autouse=True)
def _isolate_engine_output(tmp_path, monkeypatch):
    """将所有测试中的引擎图片输出重定向到临时目录。

    engine.pdf_parser.extractor 内部用硬编码 DEFAULT_OUTPUT_DIR 保存提取的图片
    （data/outputs/{paper_id}/figures/）。任何调用 parse_pdf 的测试（如
    test_pdf_parser）都会在真实 data/ 目录产生残留。此处统一重定向到 tmp，
    避免测试污染数据目录。
    """
    import engine.pdf_parser.extractor as extractor_mod

    monkeypatch.setattr(extractor_mod, "DEFAULT_OUTPUT_DIR", tmp_path / "outputs")


@pytest.fixture(scope="session")
def sample_pdf_path() -> Path:
    """示例论文 PDF 路径（Phase 2 时添加测试 fixture 文件）。"""
    fixture = PROJECT_ROOT / "data" / "fixtures" / "sample_paper.pdf"
    if not fixture.exists():
        pytest.skip("缺少测试 fixture：data/fixtures/sample_paper.pdf")
    return fixture
