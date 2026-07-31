"""API 路由聚合器。

注册所有端点路由到统一前缀下。
"""

from fastapi import APIRouter

from backend.api.endpoints import upload, analysis

api_router = APIRouter()
api_router.include_router(upload.router, tags=["upload"])
api_router.include_router(analysis.router, tags=["analysis"])
