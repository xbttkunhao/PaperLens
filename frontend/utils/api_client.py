"""后端通信客户端。

集中管理 base URL、请求、错误处理。

约定：
- 所有业务方法（upload/start/status/result/delete）返回 dict；
  成功时返回后端 JSON，失败时返回 {"error": code, "detail": message}。
- health_check 返回 bool（连通性探活）。
- 基于 requests 同步客户端（Streamlit 每次 rerun 是同步的，无法 await async）。
"""

from __future__ import annotations

import requests


class APIClient:
    """FastAPI 后端客户端。"""

    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url.rstrip("/")
        self._session = requests.Session()
        self._timeout = 30  # 秒

    # ---- 内部请求封装 ----
    def _request(self, method: str, path: str, **kwargs) -> dict:
        """统一请求入口：发送请求并处理错误。

        Returns:
            成功时返回响应 JSON dict；失败时返回 {"error": ..., "detail": ...}。
        """
        url = f"{self.base_url}{path}"
        try:
            resp = self._session.request(method, url, timeout=self._timeout, **kwargs)
        except requests.RequestException as exc:
            return {"error": "connection_error", "detail": f"无法连接后端：{exc}"}

        if resp.status_code >= 400:
            # 解析后端结构化错误 {error, detail}，兼容 FastAPI 422 校验错误格式
            try:
                body = resp.json()
            except ValueError:
                body = {}
            error_code = body.get("error", f"http_{resp.status_code}")
            detail = body.get("detail", resp.text[:200])
            if isinstance(detail, list):  # FastAPI validation errors
                msgs = [str(d.get("msg", d)) for d in detail if isinstance(d, dict)]
                detail = "；".join(msgs) if msgs else resp.text[:200]
            return {"error": error_code, "detail": str(detail)}

        try:
            return resp.json()
        except ValueError:
            return {"error": "invalid_response", "detail": "后端返回非 JSON 响应"}

    # ---- 探活 ----
    def health_check(self) -> bool:
        """检查后端是否可用（GET /api/health，无版本前缀）。"""
        try:
            resp = self._session.get(f"{self.base_url}/api/health", timeout=5)
            return resp.ok
        except requests.RequestException:
            return False

    def check_api_key(self, provider: str, api_key: str) -> bool:
        """校验 API Key 连通性。

        后端 Key 有效性在分析时才暴露（create_provider 不发起网络请求），
        因此这里只验证后端可达性。返回 bool。
        """
        return self.health_check()

    # ---- 上传与分析 ----
    def upload_pdf(self, file_bytes: bytes, filename: str, content_type: str = "application/pdf") -> dict:
        """上传 PDF（multipart），返回 {paper_id, filename, pages}。"""
        files = {"file": (filename, file_bytes, content_type)}
        return self._request("POST", "/api/v1/upload", files=files)

    def start_analysis(
        self,
        paper_id: str,
        provider: str,
        api_key: str,
        model: str | None = None,
        options: dict | None = None,
    ) -> dict:
        """触发分析，返回 {task_id, paper_id, status}。"""
        payload: dict = {"provider": provider, "api_key": api_key}
        if model:
            payload["model"] = model
        if options:
            payload["options"] = options
        return self._request("POST", f"/api/v1/analyze/{paper_id}", json=payload)

    def get_analysis_status(self, paper_id: str) -> dict:
        """查询分析状态，返回 {paper_id, status, progress, message}。"""
        return self._request("GET", f"/api/v1/analyze/{paper_id}/status")

    def get_analysis_result(self, paper_id: str) -> dict:
        """获取分析结果，返回 AnalysisResult dict。"""
        return self._request("GET", f"/api/v1/analyze/{paper_id}/result")

    def delete_paper(self, paper_id: str) -> dict:
        """删除论文，返回 {deleted: true}。"""
        return self._request("DELETE", f"/api/v1/analyze/{paper_id}")


# 模块级单例
_default_client: APIClient | None = None


def get_client() -> APIClient:
    """获取全局 API 客户端单例。"""
    global _default_client
    if _default_client is None:
        _default_client = APIClient()
    return _default_client
