"""上传组件：PDF 上传、文件验证、预览。"""

import streamlit as st


def render() -> None:
    """渲染上传区域。"""
    st.title("📄 AI Paper Reading Assistant")

    uploaded_file = st.file_uploader(
        "上传论文 PDF",
        type=["pdf"],
        help="支持拖拽上传，文件大小不超过 50MB",
    )

    if uploaded_file is not None:
        # TODO(Phase 5): 文件验证（大小、格式）
        # TODO(Phase 5): 显示文件预览（文件名、页数、大小）
        st.session_state["uploaded_file"] = uploaded_file
        st.info(f"已上传：{uploaded_file.name}")

        if st.button("开始分析", type="primary", use_container_width=True):
            # TODO(Phase 5): 调用后端 API 上传并触发分析
            st.session_state["paper_analyzed"] = True
            st.rerun()
