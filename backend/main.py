"""FastAPI 应用工厂与入口。

负责：
- 创建 FastAPI 应用实例
- 配置 CORS（允许 Streamlit 前端访问）
- 注册路由
- 启动时创建数据目录（lifespan）
- 注册全局异常处理器（AppError → 结构化 JSON）

运行方式：
    uvicorn backend.main:app --reload --port 8000
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.api.router import api_router
from backend.core.config import get_settings
from backend.core.exceptions import AppError
from engine.utils.logging import setup_logging

logger = logging.getLogger(__name__)

# 后端日志（文件 + 控制台，幂等）
setup_logging("logs/app.log")


def create_app() -> FastAPI:
    """应用工厂：创建并配置 FastAPI 实例。"""
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        """应用生命周期：启动时创建必要的数据目录。"""
        settings.ensure_directories()
        yield

    app = FastAPI(
        title="AI Paper Reading Assistant API",
        description="上传论文 PDF，自动生成结构化笔记的 REST API",
        version="0.1.0",
        lifespan=lifespan,
    )

    # CORS：允许 Streamlit 前端（localhost:8501）访问
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 全局异常处理器：将 AppError 及其子类统一转换为结构化 JSON
    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        """将业务异常转换为 { error, detail } 格式的 HTTP 响应。"""
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": exc.code, "detail": exc.message},
        )

    # 注册 API 路由
    app.include_router(api_router, prefix=settings.api_prefix)

    @app.get("/api/health")
    async def health_check() -> dict:
        """健康检查端点。"""
        return {"status": "ok", "version": "0.1.0"}

    return app


app = create_app()
