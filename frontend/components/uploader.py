"""上传组件：多 PDF 上传、文件预览、触发上传与分析、示例论文。"""

from pathlib import Path

import streamlit as st

from frontend.utils.api_client import get_client

# 示例论文路径（由 tests/make_fixture.py 生成）
PROJECT_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_PDF = PROJECT_ROOT / "data" / "fixtures" / "sample_paper.pdf"


def _upload_and_start(files: list[tuple[bytes, str]]) -> list[dict]:
    """上传并触发分析多个 PDF，返回论文条目列表。"""
    client = get_client()
    provider = st.session_state.get("provider", "deepseek")
    api_keys = st.session_state.get("api_keys", {})
    api_key = api_keys.get(provider, "")
    # 本地服务（如 Ollama）免 Key：后端要求非空，用占位值
    if not api_key:
        from engine.llm.provider_config import PROVIDERS

        if not PROVIDERS[provider].require_api_key:
            api_key = "ollama"
    options = st.session_state.get("analysis_options", {})

    papers: list[dict] = []
    for file_bytes, filename in files:
        # 1. 上传
        up = client.upload_pdf(file_bytes, filename)
        if "error" in up:
            papers.append({
                "paper_id": None,
                "filename": filename,
                "pages": 0,
                "status": "failed",
                "progress": 0.0,
                "message": f"上传失败：{up['detail']}",
                "result": None,
            })
            continue
        paper_id = up["paper_id"]

        # 2. 触发分析
        analysis = client.start_analysis(
            paper_id,
            provider=provider,
            api_key=api_key,
            model=st.session_state.get("model") or None,
            options=options,
        )
        if "error" in analysis:
            papers.append({
                "paper_id": paper_id,
                "filename": up.get("filename", filename),
                "pages": up.get("pages", 0),
                "status": "failed",
                "progress": 0.0,
                "message": f"分析启动失败：{analysis['detail']}",
                "result": None,
            })
            continue
        papers.append({
            "paper_id": paper_id,
            "filename": up.get("filename", filename),
            "pages": up.get("pages", 0),
            "status": "analyzing",
            "progress": 0.0,
            "message": "等待分析",
            "result": None,
        })
    return papers


def render() -> None:
    """渲染上传区域（标题由主题 hero 提供）。"""
    st.markdown("**选择一篇或多篇论文 PDF，上传后自动并行分析。**")

    # 处理中标志：禁用按钮防止重复点击
    processing = st.session_state.get("processing", False)

    if processing:
        with st.spinner("正在上传并分析，请稍候..."):
            st.caption("⏳ 正在处理中，请勿重复操作")
        return

    uploaded_files = st.file_uploader(
        "上传论文 PDF（可多选）",
        type=["pdf"],
        accept_multiple_files=True,
        help="支持多选 / 拖拽上传，单文件不超过 50MB",
    )

    if uploaded_files:
        st.info(f"📎 已选择 {len(uploaded_files)} 个文件")

        if st.button(
            "🚀 开始分析",
            type="primary",
            use_container_width=True,
            disabled=processing,
        ):
            st.session_state["processing"] = True
            with st.spinner("正在上传并分析，请稍候..."):
                files = [(f.getvalue(), f.name) for f in uploaded_files]
                papers = _upload_and_start(files)
            st.session_state["papers"] = papers
            st.session_state["active_paper_id"] = None
            st.session_state["processing"] = False
            if papers:
                st.rerun()

    # 示例论文入口
    st.divider()
    if st.button(
        "📎 加载示例论文",
        use_container_width=True,
        disabled=processing,
    ):
        st.session_state["processing"] = True
        with st.spinner("正在上传并分析，请稍候..."):
            if SAMPLE_PDF.exists():
                papers = _upload_and_start([(SAMPLE_PDF.read_bytes(), SAMPLE_PDF.name)])
                st.session_state["papers"] = papers
                st.session_state["active_paper_id"] = None
                st.session_state["processing"] = False
                if papers:
                    st.rerun()
            else:
                st.session_state["processing"] = False
                st.warning("缺少示例论文，请先运行 `python tests/make_fixture.py` 生成。")
