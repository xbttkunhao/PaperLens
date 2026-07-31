"""Claude LLM Provider。

使用 Anthropic SDK 调用 Claude API。
- 默认模型：claude-sonnet-4-20250514（200K 上下文）
- 原生支持 system prompt
"""

from __future__ import annotations

from engine.llm.base import BaseLLMProvider

CLAUDE_DEFAULT_MODEL = "claude-sonnet-4-20250514"
CLAUDE_MAX_CONTEXT_TOKENS = 200_000


class ClaudeProvider(BaseLLMProvider):
    """Claude API Provider。"""

    def __init__(self, api_key: str, model: str | None = None):
        self._api_key = api_key
        self._model = model or CLAUDE_DEFAULT_MODEL
        # TODO(Phase 3): 初始化 anthropic 客户端

    async def generate(self, prompt: str, system_prompt: str = "", **kwargs) -> str:
        """调用 Claude 生成文本。"""
        # TODO(Phase 3): 实现 API 调用、重试、超时处理
        raise NotImplementedError("Phase 3 实现")

    def count_tokens(self, text: str) -> int:
        """估算 token 数（粗略：按 4 字符 ≈ 1 token）。"""
        return max(1, len(text) // 4)

    @property
    def max_context_tokens(self) -> int:
        return CLAUDE_MAX_CONTEXT_TOKENS

    @property
    def model_name(self) -> str:
        return self._model

    @classmethod
    def from_api_key(cls, api_key: str, model: str | None = None) -> "ClaudeProvider":
        return cls(api_key, model)
