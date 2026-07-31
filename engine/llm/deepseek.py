"""DeepSeek LLM Provider。

使用 OpenAI 兼容 SDK 调用 DeepSeek API。
- 默认模型：deepseek-chat（64K 上下文）
- Base URL: https://api.deepseek.com/v1
"""

from __future__ import annotations

from engine.llm.base import BaseLLMProvider

DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"
DEEPSEEK_DEFAULT_MODEL = "deepseek-chat"
DEEPSEEK_MAX_CONTEXT_TOKENS = 64_000


class DeepSeekProvider(BaseLLMProvider):
    """DeepSeek API Provider。"""

    def __init__(self, api_key: str, model: str | None = None):
        self._api_key = api_key
        self._model = model or DEEPSEEK_DEFAULT_MODEL
        # TODO(Phase 3): 初始化 openai 客户端（base_url 指向 DeepSeek）

    async def generate(self, prompt: str, system_prompt: str = "", **kwargs) -> str:
        """调用 DeepSeek 生成文本。"""
        # TODO(Phase 3): 实现 API 调用、重试、超时处理
        raise NotImplementedError("Phase 3 实现")

    def count_tokens(self, text: str) -> int:
        """估算 token 数（粗略：按 4 字符 ≈ 1 token）。"""
        return max(1, len(text) // 4)

    @property
    def max_context_tokens(self) -> int:
        return DEEPSEEK_MAX_CONTEXT_TOKENS

    @property
    def model_name(self) -> str:
        return self._model

    @classmethod
    def from_api_key(cls, api_key: str, model: str | None = None) -> "DeepSeekProvider":
        return cls(api_key, model)
