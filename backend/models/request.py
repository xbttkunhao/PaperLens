"""API 请求模型（Pydantic）。"""

from typing import Literal

from pydantic import BaseModel, Field

# 支持的 LLM Provider（与 engine.llm.provider_config.PROVIDERS 保持一致）
ProviderName = Literal[
    "deepseek",
    "openai",
    "claude",
    "kimi",
    "zhipu",
    "qwen",
    "groq",
    "ollama",
]


class AnalysisOptions(BaseModel):
    """分析选项开关。

    六个字段与 engine.llm.analyzer 的六类任务一一对应
    （_STAGE_KEYS: summary/contributions/method/formulas/experiments/reviewer）。
    调用 engine 时用 `model_dump()` 转为 dict 即可。
    """

    summary: bool = True
    contributions: bool = True
    method: bool = True
    formulas: bool = True
    experiments: bool = True
    reviewer: bool = True


class AnalysisRequest(BaseModel):
    """发起分析任务的请求体。"""

    provider: ProviderName = Field(default="deepseek", description="LLM Provider 名称（见 provider_config）")
    model: str | None = Field(default=None, description="模型名称，默认为 provider 默认模型")
    api_key: str = Field(min_length=1, description="用户提供的 API Key（必填，不存储）")
    options: AnalysisOptions = Field(default_factory=AnalysisOptions, description="分析选项开关")


class APIKeyCheckRequest(BaseModel):
    """API Key 验证请求体。"""

    provider: ProviderName = Field(description="LLM Provider 名称（见 provider_config）")
    api_key: str = Field(min_length=1, description="待验证的 API Key")
