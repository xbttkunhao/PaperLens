"""后端 API 集成测试（FastAPI TestClient）。

覆盖：
- 健康检查
- 上传（合法 / 非法扩展名 / 非 PDF 魔数 / 超大文件 / 无文件）
- 分析生命周期（上传 → 触发 → 轮询 → 结果 → 删除）
- 错误路径（论文不存在 / 未分析取结果 / 重复触发 / 删除）
- 请求校验（缺 API Key / 非法 provider / 无效 Key）
- 空文本（扫描件）检测

Mock 策略：分析阶段复用 test_llm_analyzer 的 MockLLMProvider，
通过 monkeypatch 替换端点模块中的 create_provider。
"""

import asyncio
import time

import pytest

from tests.test_llm_analyzer import MockLLMProvider


@pytest.fixture
def client():
    """FastAPI TestClient。"""
    from fastapi.testclient import TestClient
    from backend.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _clean_service_state(tmp_path, monkeypatch):
    """每个测试结束后清理 AnalysisService 单例状态，避免跨测试污染。

    同时将上传/输出目录重定向到临时目录，避免测试产物污染真实 data/ 目录。
    """
    from backend.core.config import get_settings
    from backend.services.analysis_service import get_analysis_service

    # 数据目录隔离：monkeypatch 会在测试结束后自动还原
    # （引擎 DEFAULT_OUTPUT_DIR 已由 conftest 的 autouse fixture 统一重定向）
    settings = get_settings()
    monkeypatch.setattr(settings, "upload_dir", tmp_path / "uploads")
    monkeypatch.setattr(settings, "output_dir", tmp_path / "outputs")
    settings.ensure_directories()

    svc = get_analysis_service()
    yield
    svc._tasks.clear()
    svc._parsed.clear()
    svc.reset_concurrency()


@pytest.fixture
def mock_llm_factory(monkeypatch):
    """将 analysis 端点中的 create_provider 替换为返回 MockLLMProvider 的工厂。"""
    import backend.api.endpoints.analysis as analysis_mod

    def _factory(name: str, api_key: str, model: str | None = None):
        return MockLLMProvider()

    monkeypatch.setattr(analysis_mod, "create_provider", _factory)


# ---------------------------------------------------------------------------
# 辅助函数
# ---------------------------------------------------------------------------
def _upload_pdf(client, sample_pdf_path) -> dict:
    """上传示例 PDF，返回响应 JSON。"""
    with open(sample_pdf_path, "rb") as f:
        resp = client.post(
            "/api/v1/upload",
            files={"file": ("sample_paper.pdf", f, "application/pdf")},
        )
    assert resp.status_code == 200, resp.text
    return resp.json()


def _start_analysis(client, paper_id: str):
    """触发分析，返回响应对象。"""
    return client.post(
        f"/api/v1/analyze/{paper_id}",
        json={"provider": "deepseek", "api_key": "sk-test"},
    )


def _wait_terminal(client, paper_id: str, timeout: float = 15.0):
    """轮询状态直到终态（complete 或 failed）。"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        resp = client.get(f"/api/v1/analyze/{paper_id}/status")
        assert resp.status_code == 200, resp.text
        data = resp.json()
        if data["status"] in ("complete", "failed"):
            return data
        time.sleep(0.05)
    pytest.fail("分析超时未到达终态")


def _wait_complete(client, paper_id: str, timeout: float = 15.0):
    """轮询状态直到 complete（遇到 failed 则测试失败）。"""
    data = _wait_terminal(client, paper_id, timeout)
    if data["status"] == "failed":
        pytest.fail(f"分析失败：{data['message']}")
    return data


# ---------------------------------------------------------------------------
# 健康检查
# ---------------------------------------------------------------------------
def test_health_check(client):
    """健康检查端点应返回 ok。"""
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


# ---------------------------------------------------------------------------
# 上传
# ---------------------------------------------------------------------------
def test_upload_valid_pdf(client, sample_pdf_path):
    """上传合法 PDF → 返回 paper_id、文件名、页数。"""
    data = _upload_pdf(client, sample_pdf_path)
    assert data["paper_id"], "应返回 paper_id"
    assert data["filename"] == "sample_paper.pdf"
    assert data["pages"] >= 1


def test_upload_invalid_extension(client):
    """上传非 PDF 扩展名 → 415 unsupported_file。"""
    resp = client.post(
        "/api/v1/upload",
        files={"file": ("notes.txt", b"%PDF-1.4\nhello", "text/plain")},
    )
    assert resp.status_code == 415
    assert resp.json()["error"] == "unsupported_file"


def test_upload_non_pdf_magic(client):
    """上传 .pdf 扩展名但内容不是 PDF → 415 unsupported_file。"""
    resp = client.post(
        "/api/v1/upload",
        files={"file": ("fake.pdf", b"this is definitely not a pdf", "application/pdf")},
    )
    assert resp.status_code == 415
    assert resp.json()["error"] == "unsupported_file"


def test_upload_too_large(client, sample_pdf_path, monkeypatch):
    """上传超过大小限制 → 413 file_too_large。"""
    from backend.core.config import get_settings

    monkeypatch.setattr(get_settings(), "max_file_size_mb", 1)  # 临时将限制降为 1MB

    with open(sample_pdf_path, "rb") as f:
        big_content = f.read() + b"0" * (2 * 1024 * 1024)  # 追加 2MB，超过限制
    resp = client.post(
        "/api/v1/upload",
        files={"file": ("big.pdf", big_content, "application/pdf")},
    )
    assert resp.status_code == 413
    assert resp.json()["error"] == "file_too_large"


def test_upload_no_file(client):
    """未提供文件 → 422 校验错误。"""
    resp = client.post("/api/v1/upload")
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# 分析
# ---------------------------------------------------------------------------
def test_analyze_without_upload(client):
    """对未上传的 paper_id 触发分析 → 404 paper_not_found。"""
    resp = _start_analysis(client, "nonexistent_paper")
    assert resp.status_code == 404
    assert resp.json()["error"] == "paper_not_found"


def test_status_before_analysis(client, sample_pdf_path):
    """已上传但未分析 → status 为 pending。"""
    data = _upload_pdf(client, sample_pdf_path)
    resp = client.get(f"/api/v1/analyze/{data['paper_id']}/status")
    assert resp.status_code == 200
    assert resp.json()["status"] == "pending"


def test_analyze_lifecycle(client, sample_pdf_path, mock_llm_factory):
    """完整流程：上传 → 触发分析 → 轮询完成 → 获取结果 → 删除。"""
    data = _upload_pdf(client, sample_pdf_path)
    paper_id = data["paper_id"]

    # 触发分析
    resp = _start_analysis(client, paper_id)
    assert resp.status_code == 200, resp.text
    assert resp.json()["task_id"] == paper_id
    assert resp.json()["status"] == "analyzing"

    # 轮询到完成
    status = _wait_complete(client, paper_id)
    assert status["progress"] == 1.0

    # 获取结果
    resp = client.get(f"/api/v1/analyze/{paper_id}/result")
    assert resp.status_code == 200, resp.text
    result = resp.json()
    assert result["paper_id"] == paper_id
    assert result["summary"], "摘要应为非空"
    assert result["core_contributions"], "核心贡献应为非空"
    assert result["method_flowchart"], "方法流程图应为非空"
    assert result["formula_explanations"], "公式解释应为非空"
    assert result["experimental_results"]["setup"], "实验设置为非空"
    assert result["reviewer_questions"], "审稿问题应为非空"

    # 结果文件已持久化到磁盘
    from backend.core.config import get_settings

    result_path = get_settings().output_dir / paper_id / "result.json"
    assert result_path.exists(), "result.json 应已写入磁盘"

    # 删除
    resp = client.delete(f"/api/v1/analyze/{paper_id}")
    assert resp.status_code == 200
    assert resp.json()["deleted"] is True

    # 删除后状态查询应 404
    resp = client.get(f"/api/v1/analyze/{paper_id}/status")
    assert resp.status_code == 404


def test_result_before_analysis(client, sample_pdf_path):
    """已上传但未分析时获取结果 → 404 analysis_not_found。"""
    data = _upload_pdf(client, sample_pdf_path)
    resp = client.get(f"/api/v1/analyze/{data['paper_id']}/result")
    assert resp.status_code == 404
    assert resp.json()["error"] == "analysis_not_found"


def test_duplicate_analysis(client, sample_pdf_path, mock_llm_factory):
    """重复触发分析：分析中返回 409，已完成返回 200（重新分析）。"""
    data = _upload_pdf(client, sample_pdf_path)
    paper_id = data["paper_id"]

    first = _start_analysis(client, paper_id)
    assert first.status_code == 200

    # Mock 分析极快，第二次触发可能已在第一次完成后 → 200（重新分析）
    # 或仍在进行中 → 409
    second = _start_analysis(client, paper_id)
    assert second.status_code in (200, 409), f"预期 200 或 409，实际 {second.status_code}"


def test_delete_paper(client, sample_pdf_path):
    """删除论文 → deleted=true，后续状态查询 404。"""
    data = _upload_pdf(client, sample_pdf_path)
    paper_id = data["paper_id"]

    resp = client.delete(f"/api/v1/analyze/{paper_id}")
    assert resp.status_code == 200
    assert resp.json()["deleted"] is True

    resp = client.get(f"/api/v1/analyze/{paper_id}/status")
    assert resp.status_code == 404


def test_delete_not_found(client):
    """删除不存在的论文 → 幂等成功（deleted=true）。"""
    resp = client.delete("/api/v1/analyze/nonexistent_paper")
    assert resp.status_code == 200
    assert resp.json()["deleted"] is True


def test_missing_api_key(client, sample_pdf_path):
    """缺 API Key（空字符串）→ 422 校验错误。"""
    data = _upload_pdf(client, sample_pdf_path)
    resp = client.post(
        f"/api/v1/analyze/{data['paper_id']}",
        json={"provider": "deepseek", "api_key": ""},
    )
    assert resp.status_code == 422


def test_invalid_provider(client, sample_pdf_path):
    """非法 provider（未在注册表中）→ 422 校验错误。"""
    data = _upload_pdf(client, sample_pdf_path)
    resp = client.post(
        f"/api/v1/analyze/{data['paper_id']}",
        json={"provider": "nonexistent", "api_key": "sk-test"},
    )
    assert resp.status_code == 422


def test_invalid_api_key(client, sample_pdf_path, monkeypatch):
    """Mock create_provider 抛 InvalidAPIKeyError → 401 invalid_api_key。"""
    import backend.api.endpoints.analysis as analysis_mod
    from backend.core.exceptions import InvalidAPIKeyError

    def _bad_factory(name: str, api_key: str, model: str | None = None):
        raise InvalidAPIKeyError("API Key 无效或缺失")

    monkeypatch.setattr(analysis_mod, "create_provider", _bad_factory)

    data = _upload_pdf(client, sample_pdf_path)
    resp = _start_analysis(client, data["paper_id"])
    assert resp.status_code == 401
    assert resp.json()["error"] == "invalid_api_key"


async def test_concurrency_limit():
    """并发分析受 semaphore 限制：5 个任务同时触发，最大并行 ≤ 3（默认）。"""
    from backend.core.config import get_settings
    from backend.services.analysis_service import get_analysis_service
    from engine.pdf_parser.extractor import ParsedDocument

    # 显式确认并发上限为 3
    assert get_settings().max_parallel_analyses == 3

    svc = get_analysis_service()
    svc.reset_concurrency()  # 用新设置重建信号量

    # 共享的并发计数器
    tracker = {"active": 0, "max": 0}

    class SlowProvider:
        """每次 generate 模拟 LLM 调用（sleep），并统计并发数。"""

        model_name = "slow-mock"
        max_context_tokens = 64000

        async def generate(self, prompt, system_prompt="", **kwargs):
            tracker["active"] += 1
            tracker["max"] = max(tracker["max"], tracker["active"])
            await asyncio.sleep(0.05)
            tracker["active"] -= 1
            return '{"summary": "ok"}'

        def count_tokens(self, text):
            return max(1, len(text) // 4)

    provider = SlowProvider()

    # 仅启用摘要任务，便于精确统计并发（每个分析 1 次 generate）
    one_task = {
        "summary": True,
        "contributions": False,
        "method": False,
        "formulas": False,
        "experiments": False,
        "reviewer": False,
    }

    # 触发 5 个分析
    paper_ids = []
    for i in range(5):
        pid = f"conc-{i}"
        doc = ParsedDocument(paper_id=pid, full_text="这是一篇用于并发测试的论文全文。")
        svc.cache_parsed(pid, doc)
        paper_ids.append(pid)
        await svc.start_analysis(pid, provider, options=one_task)

    # 等待全部完成
    for pid in paper_ids:
        for _ in range(500):
            status = svc.get_status(pid)
            if status.status in ("complete", "failed"):
                break
            await asyncio.sleep(0.01)
        assert svc.get_status(pid).status == "complete", f"{pid} 分析未完成"

    assert tracker["max"] <= 3, (
        f"最大并行 {tracker['max']} 应 ≤ 3（max_parallel_analyses）"
    )
    assert tracker["max"] >= 2, (
        f"应观察到并行（max={tracker['max']}），信号量可能未生效"
    )


async def test_analysis_empty_text_detection():
    """无可提取文本（扫描件）→ 任务标记 failed 而非空 prompt 调 LLM。"""
    from backend.services.analysis_service import get_analysis_service
    from engine.pdf_parser.extractor import ParsedDocument

    svc = get_analysis_service()
    paper_id = "empty-scan-doc"
    doc = ParsedDocument(paper_id=paper_id, full_text="   \n  ")  # 仅空白文本
    svc.cache_parsed(paper_id, doc)

    await svc.start_analysis(paper_id, MockLLMProvider(), options={"summary": True})

    # 等待后台任务进入终态（空文本检测立即完成）
    status = None
    for _ in range(50):
        status = svc.get_status(paper_id)
        if status.status in ("complete", "failed"):
            break
        await asyncio.sleep(0.05)

    assert status is not None and status.status == "failed"
    assert "扫描件" in status.message, f"应提示扫描件，实际：{status.message}"


def test_analysis_all_tasks_failed(client, sample_pdf_path, monkeypatch):
    """全部任务失败（如 API Key 无效）→ 整体状态应为 failed 而非 complete。"""
    import backend.api.endpoints.analysis as analysis_mod

    class FailingProvider:
        """所有 generate 调用都抛错的 Provider（模拟 API Key 无效）。"""

        model_name = "mock-failing"
        max_context_tokens = 64000

        async def generate(self, prompt, system_prompt="", **kwargs):
            raise RuntimeError("401 Authentication Error")

        def count_tokens(self, text):
            return max(1, len(text) // 4)

    def _factory(name: str, api_key: str, model: str | None = None):
        return FailingProvider()

    monkeypatch.setattr(analysis_mod, "create_provider", _factory)

    data = _upload_pdf(client, sample_pdf_path)
    resp = _start_analysis(client, data["paper_id"])
    assert resp.status_code == 200

    status = _wait_terminal(client, data["paper_id"])
    assert status["status"] == "failed", f"全任务失败应标记 failed，实际 {status['status']}"
    assert "分析失败" in status["message"]

    # 获取结果应 500
    resp = client.get(f"/api/v1/analyze/{data['paper_id']}/result")
    assert resp.status_code == 500
    assert resp.json()["error"] == "analysis_failed"
