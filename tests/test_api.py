"""后端 API 集成测试（FastAPI TestClient）。"""

import pytest


@pytest.fixture
def client():
    """FastAPI TestClient。"""
    from fastapi.testclient import TestClient
    from backend.main import app

    with TestClient(app) as c:
        yield c


def test_health_check(client):
    """健康检查端点应返回 ok。"""
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
