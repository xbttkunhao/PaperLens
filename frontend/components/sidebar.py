"""侧边栏组件：API Key 配置、模型选择、分析选项、主题切换、连接测试。"""

import streamlit as st

from frontend import styles
from frontend.utils.api_client import get_client

# 六类分析任务的选项键名与中文标签（与 backend AnalysisOptions 字段对应）
ANALYSIS_OPTIONS = [
    ("summary", "论文摘要"),
    ("contributions", "核心贡献"),
    ("method", "方法流程图"),
    ("formulas", "公式解释"),
    ("experiments", "实验结果"),
    ("reviewer", "审稿问题"),
]


def render() -> None:
    """渲染侧边栏配置面板。"""
    with st.sidebar:
        st.header("⚙️ 配置")

        st.subheader("🎨 主题")
        current_theme = st.session_state.get("theme", styles.DEFAULT_THEME)
        key_to_label = {key: label for key, label in styles.THEME_OPTIONS}
        label_to_key = {label: key for key, label in styles.THEME_OPTIONS}
        labels = list(label_to_key.keys())
        current_label = key_to_label.get(current_theme, key_to_label[styles.DEFAULT_THEME])
        chosen = st.radio(
            "界面风格",
            labels,
            index=labels.index(current_label),
            label_visibility="collapsed",
            horizontal=True,
        )
        selected_key = label_to_key[chosen]
        if selected_key != current_theme:
            st.session_state["theme"] = selected_key
            st.rerun()

        st.divider()
        st.subheader("LLM API Key")
        deepseek_key = st.text_input(
            "DeepSeek API Key",
            type="password",
            value=st.session_state.get("deepseek_key", ""),
            help="从 https://platform.deepseek.com 获取",
        )
        claude_key = st.text_input(
            "Claude API Key",
            type="password",
            value=st.session_state.get("claude_key", ""),
            help="从 https://console.anthropic.com 获取",
        )
        st.session_state["deepseek_key"] = deepseek_key
        st.session_state["claude_key"] = claude_key

        st.subheader("模型选择")
        provider = st.selectbox(
            "Provider",
            ["deepseek", "claude"],
            index=0 if st.session_state.get("provider") == "deepseek" else 1,
            help="选择用于分析的 LLM 提供商",
        )
        st.session_state["provider"] = provider

        model_override = st.text_input(
            "模型覆盖（可选）",
            value=st.session_state.get("model_override", ""),
            placeholder="留空使用默认模型（deepseek-chat / claude-sonnet）",
            help="例如 deepseek-reasoner；留空则使用 Provider 默认模型",
        )
        st.session_state["model_override"] = model_override

        st.subheader("分析选项")
        current = st.session_state.get("analysis_options", {})
        st.caption("选择要生成的分析类型")
        updated = dict(current)
        for key, label in ANALYSIS_OPTIONS:
            updated[key] = st.checkbox(label, value=bool(current.get(key, True)))
        st.session_state["analysis_options"] = updated

        st.divider()

        if st.button("🔌 测试连接", use_container_width=True):
            client = get_client()
            if client.health_check():
                st.success("✅ 后端连接正常")
            else:
                st.error("❌ 无法连接后端，请确认已启动（python run.py）")
