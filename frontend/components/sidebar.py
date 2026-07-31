"""侧边栏组件：API Key 配置、模型选择、分析选项。"""

import streamlit as st


def render() -> None:
    """渲染侧边栏配置面板。"""
    with st.sidebar:
        st.header("⚙️ 配置")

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
        st.session_state["provider"] = st.selectbox(
            "Provider",
            ["deepseek", "claude"],
            help="选择用于分析的 LLM 提供商",
        )

        # TODO(Phase 5): 添加"测试连接"按钮与验证逻辑
        # TODO(Phase 5): 添加分析选项开关（每类输出可选）
