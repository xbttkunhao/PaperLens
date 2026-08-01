"""DeepSeek LLM Provider（兼容层）。

DeepSeek API 与 OpenAI 兼容，现由通用 OpenAICompatibleProvider 覆盖
（见 provider_config.PROVIDERS["deepseek"]）。本模块仅保留
DeepSeekProvider 名称作为向后兼容别名，新代码请勿直接 import 本模块。
"""

from __future__ import annotations

from engine.llm.openai_compatible import OpenAICompatibleProvider

DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"
DEEPSEEK_DEFAULT_MODEL = "deepseek-v4-flash"
DEEPSEEK_MAX_CONTEXT_TOKENS = 128_000


class DeepSeekProvider(OpenAICompatibleProvider):
    """DeepSeek API Provider（兼容别名，行为等同 OpenAICompatibleProvider）。"""

    def __init__(self, api_key: str, model: str | None = None):
        super().__init__(
            api_key=api_key,
            model=model or DEEPSEEK_DEFAULT_MODEL,
            base_url=DEEPSEEK_BASE_URL,
            max_context_tokens=DEEPSEEK_MAX_CONTEXT_TOKENS,
        )
