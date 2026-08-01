"""Session State 管理。

Streamlit 每次交互会重新运行脚本，所有可变状态必须放 session_state。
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
    "uploaded_file": None,
    "filename": "",
    "paper_id": None,
    "analysis_status": None,
    "analysis_result": None,
    "paper_analyzed": False,
}


def init_state() -> None:
    """初始化缺失的 session state 键。"""
    for key, default in DEFAULT_STATE.items():
        if key not in st.session_state:
            st.session_state[key] = default


def reset_analysis() -> None:
    """重置分析状态（上传新论文时调用），保留 API Key 与 Provider 配置。"""
    st.session_state["uploaded_file"] = None
    st.session_state["filename"] = ""
    st.session_state["paper_id"] = None
    st.session_state["analysis_status"] = None
    st.session_state["analysis_result"] = None
    st.session_state["paper_analyzed"] = False
