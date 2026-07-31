"""后端通信客户端。

集中管理 base URL、重试逻辑、错误处理。
"""

from __future__ import annotations

import requests


class APIClient:
    """FastAPI 后端客户端。"""

    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self._session = requests.Session()

    def health_check(self) -> bool:
        """检查后端是否可用。"""
        try:
            resp = self._session.get(f"{self.base_url}/api/health", timeout=5)
            return resp.ok
        except requests.RequestException:
            return False

    def upload_pdf(self, file_path: str) -> dict:
        """上传 PDF 文件，返回 paper_id。"""
        # TODO(Phase 5): 实现文件上传
        raise NotImplementedError("Phase 5 实现")

    def start_analysis(self, paper_id: str, provider: str, api_key: str) -> dict:
        """触发分析任务。"""
        # TODO(Phase 5): 实现分析触发
        raise NotImplementedError("Phase 5 实现")

    def get_analysis_status(self, paper_id: str) -> dict:
        """查询分析状态。"""
        # TODO(Phase 5): 实现状态查询
        raise NotImplementedError("Phase 5 实现")

    def get_analysis_result(self, paper_id: str) -> dict:
        """获取分析结果。"""
        # TODO(Phase 5): 实现结果获取
        raise NotImplementedError("Phase 5 实现")

    def check_api_key(self, provider: str, api_key: str) -> bool:
        """验证 API Key 有效性。"""
        # TODO(Phase 5): 实现 API Key 验证
        raise NotImplementedError("Phase 5 实现")


_default_client: APIClient | None = None


def get_client() -> APIClient:
    """获取全局 API 客户端单例。"""
    global _default_client
    if _default_client is None:
        _default_client = APIClient()
    return _default_client
