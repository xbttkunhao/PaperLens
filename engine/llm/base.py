"""LLM Provider 抽象接口。

所有 LLM Provider（DeepSeek、Claude 等）实现该接口。
同时提供 create_provider 工厂函数，按名称创建具体 Provider 实例。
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


def create_provider(name: str, api_key: str, model: str | None = None) -> BaseLLMProvider:
    """按名称创建 Provider 实例（注册表驱动）。

    支持 engine.llm.provider_config.PROVIDERS 中注册的所有 Provider，
    名称大小写不敏感；未知名称抛 ValueError。
    使用 lazy import 将具体 Provider 模块的导入放在函数内部，
    避免模块加载阶段的循环依赖（openai_compatible/claude 反向导入本模块的基类）。

    - sdk="openai"：通用 OpenAICompatibleProvider（DeepSeek/OpenAI/Kimi/
      智谱/通义/Groq/Ollama 等全部 OpenAI 兼容服务）
    - sdk="anthropic"：ClaudeProvider（Anthropic SDK，独立实现）

    Args:
        name: Provider 名称（见 PROVIDERS 注册表）。
        api_key: 用户自带的 API Key。
        model: 可选的模型名；缺省时使用各 Provider 的默认模型。

    Returns:
        BaseLLMProvider 实例。

    Raises:
        ValueError: 当 name 不是受支持的 Provider 名称时。
    """
    from engine.llm.provider_config import get_provider

    cfg = get_provider(name)  # 未知名称抛 ValueError

    if cfg.sdk == "anthropic":
        from engine.llm.claude import ClaudeProvider

        return ClaudeProvider(api_key, model or cfg.default_model)

    # OpenAI 兼容 SDK（默认分支，覆盖 deepseek/openai/kimi/zhipu/qwen/groq/ollama）
    from engine.llm.openai_compatible import OpenAICompatibleProvider

    return OpenAICompatibleProvider(
        api_key=api_key,
        model=model or cfg.default_model,
        base_url=cfg.base_url,
        max_context_tokens=cfg.max_context_tokens,
        require_api_key=cfg.require_api_key,
    )
