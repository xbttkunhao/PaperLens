"""FastAPI 应用工厂与入口。

负责：
- 创建 FastAPI 应用实例
- 配置 CORS（允许 Streamlit 前端访问）
- 注册路由
- 启动时创建数据目录
- 注册全局异常处理器

运行方式：
    uvicorn backend.main:app --reload --port 8000
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.core.config import get_settings
from backend.api.router import api_router


def create_app() -> FastAPI:
    """应用工厂：创建并配置 FastAPI 实例。"""
    settings = get_settings()

    app = FastAPI(
        title="AI Paper Reading Assistant API",
        description="上传论文 PDF，自动生成结构化笔记的 REST API",
        version="0.1.0",
    )

    # CORS：允许 Streamlit 前端（localhost:8501）访问
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 注册 API 路由
    app.include_router(api_router, prefix=settings.api_prefix)

    @app.on_event("startup")
    async def on_startup() -> None:
        """启动时创建必要的数据目录。"""
        settings.ensure_directories()

    @app.get("/api/health")
    async def health_check() -> dict:
        """健康检查端点。"""
        return {"status": "ok", "version": "0.1.0"}

    return app


app = create_app()
