"""Session State 管理。

Streamlit 每次交互会重新运行脚本，所有可变状态必须放 session_state。

多论文模型：
- papers: list[dict] — 已上传/分析中的论文
  [{paper_id, filename, pages, status, progress, message, result}]
- active_paper_id: str | None — 当前在结果视图查看的论文 ID

多 Provider 模型：
- provider: str — 当前选中的 Provider 名（见 provider_config.PROVIDERS）
- model: str — 当前模型名（空 = 用 Provider 默认模型）
- api_keys: dict[str, str] — 各 Provider 的 API Key（provider 名 → Key）
"""

import streamlit as st

from frontend.utils import config_store

# 默认状态键
DEFAULT_STATE = {
    "provider": "deepseek",
    "model": "",
    "api_keys": {},
    "theme": "dark",
    "analysis_options": {
        "summary": True,
        "contributions": True,
        "method": True,
        "formulas": True,
        "experiments": True,
        "reviewer": True,
    },
    "papers": [],
    "active_paper_id": None,
    "processing": False,  # 上传/分析处理中标志（防重复点击）
}


def _migrate_legacy_state(saved: dict) -> None:
    """迁移旧版本状态键（deepseek_key/claude_key/model_override → api_keys/model）。

    兼容：旧版 data/user_config.json 与旧 session 中的键名。
    """
    api_keys = dict(st.session_state.get("api_keys", {}))
    migrated = False
    # 旧 Key 字段 → api_keys dict（saved 是持久化的旧格式；session_state 是旧会话）
    for old_key, prov in (("deepseek_key", "deepseek"), ("claude_key", "claude")):
        val = saved.get(old_key) or st.session_state.get(old_key, "")
        if val:
            api_keys.setdefault(prov, val)
            migrated = True
    if migrated:
        st.session_state["api_keys"] = api_keys
    # 旧 model_override → model
    if not st.session_state.get("model") and (
        saved.get("model_override") or st.session_state.get("model_override", "")
    ):
        st.session_state["model"] = saved.get("model_override") or st.session_state.get(
            "model_override", ""
        )


def init_state() -> None:
    """初始化缺失的 session state 键（本地保存过的配置优先加载）。"""
    saved = config_store.load_config()
    for key, default in DEFAULT_STATE.items():
        if key in st.session_state:
            continue
        value = saved.get(key, default)
        # 分析选项：保存值与默认值合并，保证六项齐全（用户可能只改过部分）
        if key == "analysis_options" and isinstance(value, dict):
            merged = dict(default)
            merged.update(value)
            value = merged
        st.session_state[key] = value
    _migrate_legacy_state(saved)


def reset_analysis() -> None:
    """重置分析状态（上传新论文时调用），保留 API Key 与 Provider 配置。"""
    st.session_state["papers"] = []
    st.session_state["active_paper_id"] = None
    st.session_state["processing"] = False


def get_paper(paper_id: str) -> dict | None:
    """按 ID 查找论文条目。"""
    for p in st.session_state.get("papers", []):
        if p.get("paper_id") == paper_id:
            return p
    return None


def get_active_paper() -> dict | None:
    """获取当前在结果视图查看的论文条目。"""
    pid = st.session_state.get("active_paper_id")
    if not pid:
        return None
    return get_paper(pid)
