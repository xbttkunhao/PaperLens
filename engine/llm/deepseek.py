"""DeepSeek LLM Provider。

使用 OpenAI 兼容 SDK 调用 DeepSeek API。
- 默认模型：deepseek-chat（64K 上下文）
- Base URL: https://api.deepseek.com/v1
"""

from __future__ import annotations

import asyncio
import logging

from engine.llm.base import BaseLLMProvider

logger = logging.getLogger(__name__)

DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"
DEEPSEEK_DEFAULT_MODEL = "deepseek-chat"
DEEPSEEK_MAX_CONTEXT_TOKENS = 64_000

# 重试参数：最多重试 3 次，间隔 1s → 2s → 4s（指数退避）
MAX_RETRIES = 3
RETRY_BASE_DELAY = 1.0


class DeepSeekProvider(BaseLLMProvider):
    """DeepSeek API Provider。

    底层使用 openai 的 AsyncOpenAI 客户端（DeepSeek 接口与 OpenAI 兼容）。
    """

    def __init__(self, api_key: str, model: str | None = None):
        """初始化 Provider。

        Args:
            api_key: DeepSeek API Key，必填。
            model: 模型名；缺省时使用 DEEPSEEK_DEFAULT_MODEL。

        Raises:
            ValueError: 未提供 API Key。
            ImportError: 未安装 openai SDK。
        """
        if not api_key or not str(api_key).strip():
            raise ValueError("未提供 DeepSeek API Key")
        self._api_key = str(api_key).strip()
        self._model = model or DEEPSEEK_DEFAULT_MODEL

        # 懒加载 openai SDK，避免未安装时阻塞应用启动
        try:
            from openai import AsyncOpenAI
        except ImportError as exc:
            raise ImportError(
                "未安装 openai SDK，请先执行 `pip install openai`"
            ) from exc

        self._client = AsyncOpenAI(api_key=self._api_key, base_url=DEEPSEEK_BASE_URL)

    async def generate(self, prompt: str, system_prompt: str = "", **kwargs) -> str:
        """调用 DeepSeek 生成文本。

        使用 OpenAI 兼容的 chat.completions 接口；内置指数退避重试，
        对 429 限流 / 5xx 服务端错误 / 超时 / 连接错误最多重试 3 次
        （间隔 1s → 2s → 4s）。kwargs 透传 max_tokens、temperature 等
        参数给 API。

        Args:
            prompt: 用户提示词。
            system_prompt: 系统提示词（可选）。
            **kwargs: 透传给 chat.completions.create 的额外参数。

        Returns:
            模型生成的文本内容。

        Raises:
            RuntimeError: 多次重试后仍失败，或返回内容为空。
        """
        # 组装 OpenAI 风格的消息列表
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        last_exc: Exception | None = None
        for attempt in range(MAX_RETRIES + 1):  # 初始 1 次 + 最多重试 MAX_RETRIES 次
            try:
                response = await self._client.chat.completions.create(
                    model=self._model,
                    messages=messages,
                    **kwargs,
                )
                content = response.choices[0].message.content
                if not content:
                    raise RuntimeError("DeepSeek 返回内容为空")
                return content
            except Exception as exc:  # noqa: BLE001 需统一捕获判断是否可重试
                last_exc = exc
                if not self._is_retryable(exc):
                    raise
                if attempt >= MAX_RETRIES:
                    break
                delay = RETRY_BASE_DELAY * (2**attempt)  # 1s → 2s → 4s
                logger.warning(
                    "DeepSeek 调用失败（第 %d 次），%.1fs 后重试：%s",
                    attempt + 1,
                    delay,
                    exc,
                )
                await asyncio.sleep(delay)

        raise RuntimeError(
            f"DeepSeek API 重试 {MAX_RETRIES} 次后仍失败：{last_exc}"
        ) from last_exc

    @staticmethod
    def _is_retryable(exc: Exception) -> bool:
        """判断异常是否可重试：429 限流、5xx 服务端错误、超时、连接错误。

        对 SDK 版本差异做了兼容处理（getattr 缺省回退）。
        """
        try:
            import openai
        except ImportError:
            return False

        # 过滤掉 SDK 中不存在的异常类，避免 isinstance 收到 None
        retry_types = tuple(
            t
            for t in (
                getattr(openai, "APIConnectionError", None),
                getattr(openai, "APITimeoutError", None),
                getattr(openai, "RateLimitError", None),
            )
            if t is not None
        )
        if isinstance(exc, retry_types):
            return True
        # 其余 5xx（502/503/504 等）通过状态码判断
        status_error = getattr(openai, "APIStatusError", ())
        if isinstance(exc, status_error):
            return 500 <= exc.status_code < 600
        return False

    def count_tokens(self, text: str) -> int:
        """估算 token 数，与 extractor.count_tokens_approx 保持一致。"""
        try:
            from engine.pdf_parser.extractor import count_tokens_approx

            return count_tokens_approx(text)
        except ImportError:  # extractor 未就绪时的退化实现
            return max(1, len(text) // 4)

    @property
    def max_context_tokens(self) -> int:
        """最大上下文 token 数。"""
        return DEEPSEEK_MAX_CONTEXT_TOKENS

    @property
    def model_name(self) -> str:
        """当前模型名称。"""
        return self._model

    @classmethod
    def from_api_key(cls, api_key: str, model: str | None = None) -> "DeepSeekProvider":
        """根据 API Key 创建 Provider 实例。"""
        return cls(api_key, model)
