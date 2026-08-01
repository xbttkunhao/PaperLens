"""上传组件：PDF 上传、文件预览、触发上传与分析、示例论文。"""

from pathlib import Path

import streamlit as st

from frontend.utils.api_client import get_client

# 示例论文路径（由 tests/make_fixture.py 生成）
PROJECT_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_PDF = PROJECT_ROOT / "data" / "fixtures" / "sample_paper.pdf"


def _upload_and_analyze(file_bytes: bytes, filename: str) -> None:
    """调用后端上传 PDF 并触发分析，失败时展示错误。"""
    client = get_client()
    provider = st.session_state.get("provider", "deepseek")
    api_key = st.session_state.get(f"{provider}_key", "")

    # 1. 上传 PDF
    upload_result = client.upload_pdf(file_bytes, filename)
    if "error" in upload_result:
        st.error(f"上传失败：{upload_result['detail']}")
        return
    paper_id = upload_result["paper_id"]
    st.session_state["paper_id"] = paper_id
    st.session_state["filename"] = upload_result.get("filename", filename)

    # 2. 触发分析
    analysis = client.start_analysis(
        paper_id,
        provider=provider,
        api_key=api_key,
        model=st.session_state.get("model_override") or None,
        options=st.session_state.get("analysis_options", {}),
    )
    if "error" in analysis:
        st.error(f"分析启动失败：{analysis['detail']}")
        return

    st.session_state["analysis_status"] = "analyzing"
    st.rerun()


def render() -> None:
    """渲染上传区域。"""
    st.title("📄 AI Paper Reading Assistant")
    st.caption("上传论文 PDF，自动生成结构化笔记：摘要、核心贡献、方法流程图、公式解释、实验结果与审稿问题。")

    uploaded_file = st.file_uploader(
        "上传论文 PDF",
        type=["pdf"],
        help="支持拖拽上传，文件大小不超过 50MB",
    )

    if uploaded_file is not None:
        file_bytes = uploaded_file.getvalue()
        size_kb = len(file_bytes) / 1024

        # 文件预览
        st.info(f"📎 {uploaded_file.name}（{size_kb:.1f} KB）")
        st.session_state["uploaded_file"] = uploaded_file

        if st.button("开始分析", type="primary", use_container_width=True):
            _upload_and_analyze(file_bytes, uploaded_file.name)

    # 示例论文入口
    st.divider()
    if st.button("📎 加载示例论文", use_container_width=True):
        if SAMPLE_PDF.exists():
            _upload_and_analyze(SAMPLE_PDF.read_bytes(), SAMPLE_PDF.name)
        else:
            st.warning("缺少示例论文，请先运行 `python tests/make_fixture.py` 生成。")
