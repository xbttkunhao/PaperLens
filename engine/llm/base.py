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
    """按名称创建 Provider 实例。

    支持 'deepseek' 与 'claude'，名称大小写不敏感；未知名称抛 ValueError。
    使用 lazy import 将具体 Provider 模块的导入放在函数内部，
    避免模块加载阶段的循环依赖（deepseek/claude 反向导入本模块的基类）。

    Args:
        name: Provider 名称（'deepseek' | 'claude'）。
        api_key: 用户自带的 API Key。
        model: 可选的模型名；缺省时使用各 Provider 的默认模型。

    Returns:
        BaseLLMProvider 实例。

    Raises:
        ValueError: 当 name 不是受支持的 Provider 名称时。
    """
    normalized = (name or "").strip().lower()

    if normalized == "deepseek":
        # 函数内导入，避免循环依赖
        from engine.llm.deepseek import DeepSeekProvider

        return DeepSeekProvider(api_key, model)

    if normalized == "claude":
        from engine.llm.claude import ClaudeProvider

        return ClaudeProvider(api_key, model)

    raise ValueError(
        f"未知的 Provider 名称：{name!r}，可选值：'deepseek'、'claude'"
    )
