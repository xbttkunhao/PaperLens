"""API 请求模型（Pydantic）。"""

from pydantic import BaseModel, Field


class AnalysisRequest(BaseModel):
    """发起分析任务的请求体。"""

    provider: str = Field(default="deepseek", description="LLM Provider: deepseek | claude")
    model: str | None = Field(default=None, description="模型名称，默认为 provider 默认模型")
    api_key: str = Field(default="", description="用户提供的 API Key")
    options: dict = Field(default_factory=dict, description="分析选项开关")


class APIKeyCheckRequest(BaseModel):
    """API Key 验证请求体。"""

    provider: str = Field(description="LLM Provider: deepseek | claude")
    api_key: str = Field(description="待验证的 API Key")
