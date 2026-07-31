"""pytest 共享 fixture 与配置。"""

import sys
from pathlib import Path

# 确保项目根目录在 sys.path 中
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pytest


@pytest.fixture(scope="session")
def sample_pdf_path() -> Path:
    """示例论文 PDF 路径（Phase 2 时添加测试 fixture 文件）。"""
    fixture = PROJECT_ROOT / "data" / "fixtures" / "sample_paper.pdf"
    if not fixture.exists():
        pytest.skip("缺少测试 fixture：data/fixtures/sample_paper.pdf")
    return fixture
