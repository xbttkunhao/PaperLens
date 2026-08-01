"""前端 API 客户端测试（mock requests.Session，无真实网络）。

覆盖：
- health_check（成功 / 连接错误）
- 上传 / 触发分析 / 状态 / 结果 / 删除（验证 URL、请求体、错误处理）
- get_client 单例
"""

from unittest.mock import MagicMock

import pytest
import requests


@pytest.fixture
def api_client():
    """APIClient 实例，内部 _session 替换为 MagicMock。"""
    from frontend.utils.api_client import APIClient

    client = APIClient(base_url="http://localhost:8000")
    client._session = MagicMock()
    return client


def _mock_response(status_code: int = 200, payload: dict | None = None):
    """构造模拟 HTTP 响应对象。"""
    resp = MagicMock()
    resp.status_code = status_code
    resp.ok = status_code < 400
    resp.json = MagicMock(return_value=payload if payload is not None else {})
    resp.text = str(payload) if payload is not None else ""
    return resp


# ---------------------------------------------------------------------------
# health_check
# ---------------------------------------------------------------------------
def test_health_check_success(api_client):
    """后端可达 → 返回 True。"""
    api_client._session.get.return_value = _mock_response(200, {"status": "ok"})
    assert api_client.health_check() is True
    api_client._session.get.assert_called_once_with(
        "http://localhost:8000/api/health", timeout=5
    )


def test_health_check_server_error(api_client):
    """后端返回 500 → 返回 False。"""
    api_client._session.get.return_value = _mock_response(500)
    assert api_client.health_check() is False


def test_health_check_connection_error(api_client):
    """后端不可达 → 返回 False。"""
    api_client._session.get.side_effect = requests.ConnectionError("refused")
    assert api_client.health_check() is False


# ---------------------------------------------------------------------------
# 上传
# ---------------------------------------------------------------------------
def test_upload_pdf_success(api_client):
    """上传 PDF → 返回 paper_id / filename / pages，验证 multipart 请求。"""
    api_client._session.request.return_value = _mock_response(
        200, {"paper_id": "p123", "filename": "a.pdf", "pages": 3}
    )
    result = api_client.upload_pdf(b"%PDF-1.4 fake", "a.pdf")

    assert result == {"paper_id": "p123", "filename": "a.pdf", "pages": 3}
    # 验证 URL 与方法
    api_client._session.request.assert_called_once()
    args, kwargs = api_client._session.request.call_args
    assert args[0] == "POST"
    assert args[1] == "http://localhost:8000/api/v1/upload"
    # 验证 multipart files
    files = kwargs["files"]
    assert "file" in files
    name, data, ctype = files["file"]
    assert name == "a.pdf"
    assert data == b"%PDF-1.4 fake"
    assert ctype == "application/pdf"


def test_upload_pdf_too_large(api_client):
    """后端返回 413 → 返回结构化错误。"""
    api_client._session.request.return_value = _mock_response(
        413, {"error": "file_too_large", "detail": "文件超过大小限制"}
    )
    result = api_client.upload_pdf(b"x" * 1024, "big.pdf")
    assert result["error"] == "file_too_large"
    assert "大小限制" in result["detail"]


def test_upload_pdf_connection_error(api_client):
    """后端不可达 → 返回 connection_error。"""
    api_client._session.request.side_effect = requests.ConnectionError("refused")
    result = api_client.upload_pdf(b"data", "a.pdf")
    assert result["error"] == "connection_error"


# ---------------------------------------------------------------------------
# 触发分析
# ---------------------------------------------------------------------------
def test_start_analysis_with_options(api_client):
    """触发分析 → 验证 JSON 请求体含 provider/api_key/options。"""
    api_client._session.request.return_value = _mock_response(
        200, {"task_id": "p123", "paper_id": "p123", "status": "analyzing"}
    )
    options = {"summary": True, "reviewer": False}
    result = api_client.start_analysis(
        "p123", provider="deepseek", api_key="sk-test", model="deepseek-reasoner", options=options
    )

    assert result["status"] == "analyzing"
    args, kwargs = api_client._session.request.call_args
    assert args[0] == "POST"
    assert args[1] == "http://localhost:8000/api/v1/analyze/p123"
    body = kwargs["json"]
    assert body["provider"] == "deepseek"
    assert body["api_key"] == "sk-test"
    assert body["model"] == "deepseek-reasoner"
    assert body["options"] == options


def test_start_analysis_missing_fields_422(api_client):
    """后端 422 校验错误（FastAPI 格式）→ 提取 msg 拼接为 detail。"""
    api_client._session.request.return_value = _mock_response(422, {
        "detail": [{"loc": ["body", "api_key"], "msg": "String should have at least 1 character"}]
    })
    result = api_client.start_analysis("p123", provider="deepseek", api_key="")
    assert result["error"] == "http_422"
    assert "at least 1 character" in result["detail"]


# ---------------------------------------------------------------------------
# 状态 / 结果 / 删除
# ---------------------------------------------------------------------------
def test_get_analysis_status(api_client):
    """查询状态 → 返回 status/progress/message。"""
    api_client._session.request.return_value = _mock_response(
        200, {"paper_id": "p123", "status": "analyzing", "progress": 0.5, "message": "生成摘要"}
    )
    result = api_client.get_analysis_status("p123")
    assert result["status"] == "analyzing"
    assert result["progress"] == 0.5
    args, kwargs = api_client._session.request.call_args
    assert args[0] == "GET"
    assert args[1] == "http://localhost:8000/api/v1/analyze/p123/status"


def test_get_analysis_result(api_client):
    """获取结果 → 返回 AnalysisResult dict。"""
    payload = {"paper_id": "p123", "summary": "摘要", "core_contributions": ["c1"]}
    api_client._session.request.return_value = _mock_response(200, payload)
    result = api_client.get_analysis_result("p123")
    assert result["summary"] == "摘要"
    assert result["core_contributions"] == ["c1"]


def test_get_analysis_result_not_found(api_client):
    """结果不存在（未开始）→ 404 结构化错误。"""
    api_client._session.request.return_value = _mock_response(
        404, {"error": "analysis_not_found", "detail": "尚未开始分析"}
    )
    result = api_client.get_analysis_result("nope")
    assert result["error"] == "analysis_not_found"


def test_delete_paper(api_client):
    """删除论文 → 验证 DELETE 方法与 URL。"""
    api_client._session.request.return_value = _mock_response(200, {"deleted": True})
    result = api_client.delete_paper("p123")
    assert result["deleted"] is True
    args, kwargs = api_client._session.request.call_args
    assert args[0] == "DELETE"
    assert args[1] == "http://localhost:8000/api/v1/analyze/p123"


# ---------------------------------------------------------------------------
# 单例
# ---------------------------------------------------------------------------
def test_get_client_singleton():
    """get_client 应返回同一实例。"""
    from frontend.utils import api_client as api_client_mod

    api_client_mod._default_client = None  # 重置单例
    c1 = api_client_mod.get_client()
    c2 = api_client_mod.get_client()
    assert c1 is c2
