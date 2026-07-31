"""LLM Provider 抽象接口。

所有 LLM Provider（DeepSeek、Claude 等）实现该接口。
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class BaseLLMProvider(ABC):
    """LLM Provider 抽象基类。"""

    @abstractmethod
    async def generate(self, prompt: str, system_prompt: str = "", **kwargs) -> str:
        """生成文本响应。"""
        ...

    @abstractmethod
    def count_tokens(self, text: str) -> int:
        """估算文本 token 数。"""
        ...

    @property
    @abstractmethod
    def max_context_tokens(self) -> int:
        """最大上下文 token 数。"""
        ...

    @property
    @abstractmethod
    def model_name(self) -> str:
        """当前模型名称。"""
        ...

    @classmethod
    @abstractmethod
    def from_api_key(cls, api_key: str, model: str | None = None) -> "BaseLLMProvider":
        """根据 API Key 创建 Provider 实例。"""
        ...
