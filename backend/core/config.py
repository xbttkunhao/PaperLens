"""应用配置管理（基于 pydantic-settings）。

支持从环境变量 / .env 文件读取配置。
"""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# 项目根目录（backend/core/config.py 的上上级）
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """全局配置项。"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM API Keys（用户自带，实际以请求体传入为准；此处仅保留环境变量声明）
    deepseek_api_key: str = ""
    anthropic_api_key: str = ""

    # 默认 Provider（见 engine.llm.provider_config.PROVIDERS）
    default_model: str = "deepseek"

    # 路径配置
    project_root: Path = PROJECT_ROOT
    upload_dir: Path = PROJECT_ROOT / "data" / "uploads"
    output_dir: Path = PROJECT_ROOT / "data" / "outputs"

    # 文件限制
    max_file_size_mb: int = 50
    allowed_extensions: list[str] = [".pdf"]

    # 并发控制：同时进行的分析任务数上限（1-5）
    max_parallel_analyses: int = Field(default=3, ge=1, le=5)

    # API 配置
    api_prefix: str = "/api/v1"
    cors_origins: list[str] = [
        "http://localhost:8501",
        "http://127.0.0.1:8501",
    ]

    def ensure_directories(self) -> None:
        """确保必要的数据目录存在。"""
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    """获取全局配置单例。"""
    return Settings()
