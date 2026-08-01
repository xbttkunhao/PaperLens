"""Session State 管理。

Streamlit 每次交互会重新运行脚本，所有可变状态必须放 session_state。

多论文模型：
- papers: list[dict] — 已上传/分析中的论文
  [{paper_id, filename, pages, status, progress, message, result}]
- active_paper_id: str | None — 当前在结果视图查看的论文 ID
"""

import streamlit as st

# 默认状态键
DEFAULT_STATE = {
    "deepseek_key": "",
    "claude_key": "",
    "provider": "deepseek",
    "theme": "dark",
    "model_override": "",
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


def init_state() -> None:
    """初始化缺失的 session state 键。"""
    for key, default in DEFAULT_STATE.items():
        if key not in st.session_state:
            st.session_state[key] = default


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
