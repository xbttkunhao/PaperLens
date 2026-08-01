"""LLM Provider 注册表。

所有 Provider 的配置集中在此：显示名、API base_url、默认模型、可选模型列表、
SDK 类型、API Key 说明等。前端侧边栏与后端 create_provider 均从此表读取——
新增 Provider 只需在此添加一条配置，无需改其他代码。

模型名称与 base_url 依据 2026 年各厂商官方文档整理；模型更新频繁，
以各厂商官网为准（前端下拉栏保留"自定义"输入兜底）。
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ProviderConfig:
    """单个 Provider 的静态配置。"""

    name: str                 # 内部名称（deepseek / openai / claude ...）
    label: str                # 前端显示名
    sdk: str                  # "openai"（OpenAI 兼容 SDK）| "anthropic"（Claude SDK）
    base_url: str             # API 端点
    default_model: str        # 默认模型
    models: tuple[str, ...]   # 前端下拉栏可选模型列表（不含自定义）
    api_key_help: str = ""    # Key 获取地址说明（前端 help 提示）
    max_context_tokens: int = 128_000
    require_api_key: bool = True  # 本地服务（Ollama）可免 Key


PROVIDERS: dict[str, ProviderConfig] = {
    "deepseek": ProviderConfig(
        name="deepseek",
        label="DeepSeek",
        sdk="openai",
        base_url="https://api.deepseek.com/v1",
        default_model="deepseek-v4-flash",
        models=("deepseek-v4-flash", "deepseek-v4-pro", "deepseek-v3.2", "deepseek-r1-0528"),
        api_key_help="https://platform.deepseek.com",
        max_context_tokens=128_000,
    ),
    "openai": ProviderConfig(
        name="openai",
        label="OpenAI",
        sdk="openai",
        base_url="https://api.openai.com/v1",
        default_model="gpt-5.4-mini",
        models=("gpt-5.5", "gpt-5.4", "gpt-5.4-mini", "gpt-5.4-nano"),
        api_key_help="https://platform.openai.com/api-keys",
        max_context_tokens=128_000,
    ),
    "claude": ProviderConfig(
        name="claude",
        label="Claude",
        sdk="anthropic",
        base_url="https://api.anthropic.com",
        default_model="claude-sonnet-5",
        models=(
            "claude-sonnet-5",
            "claude-opus-4-8",
            "claude-haiku-4-5-20251001",
            "claude-fable-5",
        ),
        api_key_help="https://console.anthropic.com",
        max_context_tokens=200_000,
    ),
    "kimi": ProviderConfig(
        name="kimi",
        label="Kimi（月之暗面）",
        sdk="openai",
        base_url="https://api.moonshot.cn/v1",
        default_model="kimi-k2.6",
        models=("kimi-k2.6", "kimi-k2.5", "moonshot-v1-8k", "moonshot-v1-32k", "moonshot-v1-128k"),
        api_key_help="https://platform.moonshot.cn",
        max_context_tokens=262_000,
    ),
    "zhipu": ProviderConfig(
        name="zhipu",
        label="智谱 GLM",
        sdk="openai",
        base_url="https://open.bigmodel.cn/api/paas/v4",
        default_model="GLM-4.7-Flash",
        models=("GLM-4.7-Flash", "GLM-5", "GLM-5.1", "GLM-5-Turbo"),
        api_key_help="https://open.bigmodel.cn",
        max_context_tokens=128_000,
    ),
    "qwen": ProviderConfig(
        name="qwen",
        label="通义千问",
        sdk="openai",
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        default_model="qwen3.6-plus",
        models=("qwen3.6-plus", "qwen3-max", "qwen3-coder-plus", "qwen3"),
        api_key_help="https://bailian.console.aliyun.com",
        max_context_tokens=131_000,
    ),
    "groq": ProviderConfig(
        name="groq",
        label="Groq",
        sdk="openai",
        base_url="https://api.groq.com/openai/v1",
        default_model="llama-3.1-8b-instant",
        models=(
            "llama-3.1-8b-instant",
            "llama-3.3-70b-versatile",
            "qwen/qwen3-32b",
            "openai/gpt-oss-120b",
        ),
        api_key_help="https://console.groq.com",
        max_context_tokens=131_000,
    ),
    "ollama": ProviderConfig(
        name="ollama",
        label="Ollama（本地）",
        sdk="openai",
        base_url="http://localhost:11434/v1",
        default_model="llama3.1:8b",
        models=(
            "llama3.1:8b",
            "llama3.3:70b",
            "qwen3:30b",
            "deepseek-r1:8b",
            "mistral:7b",
            "phi4:14b",
            "gemma3:12b",
        ),
        api_key_help="本地服务：先 ollama serve，再 ollama pull <模型>",
        max_context_tokens=128_000,
        require_api_key=False,
    ),
}

# 默认 Provider（配置缺失 / 名称未知时回退）
DEFAULT_PROVIDER = "deepseek"


def get_provider(name: str | None) -> ProviderConfig:
    """按名称获取 Provider 配置；未知名称抛 ValueError（列出可选值）。"""
    key = (name or "").strip().lower()
    if key not in PROVIDERS:
        raise ValueError(
            f"未知的 Provider 名称：{name!r}，可选值：{', '.join(PROVIDERS)}"
        )
    return PROVIDERS[key]
