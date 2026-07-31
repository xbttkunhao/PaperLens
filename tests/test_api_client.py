"""Streamlit API 客户端测试（mock 后端）。"""

import pytest


def test_health_check():
    """健康检查方法应返回布尔值。"""
    from frontend.utils.api_client import APIClient

    client = APIClient(base_url="http://localhost:8000")
    # TODO(Phase 5): 实现 health_check 后完善测试
    # assert isinstance(client.health_check(), bool)
    pass
