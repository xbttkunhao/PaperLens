"""结果展示组件：Tab 式展示分析结果。"""

import streamlit as st


def render(result: dict) -> None:
    """渲染分析结果（Tab 式）。"""
    if not result:
        st.warning("暂无分析结果")
        return

    tabs = st.tabs(["📋 概览", "🧪 方法论", "📊 实验", "❓ 审稿", "📦 原始数据"])

    # Tab 1: 概览
    with tabs[0]:
        st.header(result.get("title", "论文概览"))
        if result.get("summary"):
            st.markdown("### 摘要")
            st.write(result["summary"])
        if result.get("core_contributions"):
            st.markdown("### 核心贡献")
            for c in result["core_contributions"]:
                st.markdown(f"- {c}")

    # Tab 2: 方法论
    with tabs[1]:
        if result.get("method_flowchart"):
            st.markdown("### 方法流程图")
            st.markdown(f"```mermaid\n{result['method_flowchart']}\n```")
        if result.get("formula_explanations"):
            st.markdown("### 关键公式解释")
            for f in result["formula_explanations"]:
                with st.expander(f"公式：${f.get('latex', '')}$"):
                    st.write(f.get("explanation", ""))

    # Tab 3: 实验
    with tabs[2]:
        exp = result.get("experimental_results", {})
        if exp.get("setup"):
            st.markdown("### 实验设置")
            st.write(exp["setup"])
        if exp.get("results"):
            st.markdown("### 实验结果")
            st.write(exp["results"])
        if exp.get("conclusion"):
            st.markdown("### 结论")
            st.write(exp["conclusion"])

    # Tab 4: 审稿
    with tabs[3]:
        if result.get("reviewer_questions"):
            st.markdown("### Reviewer 问题")
            for i, q in enumerate(result["reviewer_questions"], 1):
                st.markdown(f"{i}. {q}")
        # TODO(Phase 5): 添加一键复制按钮

    # Tab 5: 原始数据
    with tabs[4]:
        st.json(result)
        # TODO(Phase 5): 添加导出 Markdown 按钮

    if st.button("上传新论文", use_container_width=True):
        # TODO(Phase 5): 重置状态
        pass
