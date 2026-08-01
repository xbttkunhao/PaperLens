"""进度展示组件：轮询后端状态，实时渲染进度条与消息。

配合 Phase 4 状态机：pending → analyzing → complete / failed。
"""

import time

import streamlit as st

from frontend.utils import session
from frontend.utils.api_client import get_client

POLL_INTERVAL = 2.0  # 轮询间隔（秒）
MAX_POLLS = 600  # 上限：最多轮询 20 分钟，防止无限循环


def render(paper_id: str) -> None:
    """轮询分析状态并实时展示进度。

    - 完成后自动拉取结果存入 session 并重入到结果视图
    - 失败时展示错误并提供重新上传入口
    """
    client = get_client()
    placeholder = st.empty()

    for _ in range(MAX_POLLS):
        status_data = client.get_analysis_status(paper_id)
        if "error" in status_data:
            with placeholder.container():
                st.error(f"查询状态失败：{status_data['detail']}")
            return

        status = status_data["status"]
        progress = status_data.get("progress", 0.0)
        message = status_data.get("message", "")

        label = {
            "pending": "等待分析开始",
            "analyzing": "正在分析",
            "complete": "✅ 分析完成",
            "failed": "❌ 分析失败",
        }.get(status, status)

        with placeholder.container():
            st.subheader("🔍 正在分析论文...")
            st.progress(min(max(progress, 0.0), 1.0), text=f"{label}")
            if message:
                st.caption(message)

        if status == "complete":
            result = client.get_analysis_result(paper_id)
            if "error" not in result:
                st.session_state["analysis_result"] = result
                st.session_state["analysis_status"] = "complete"
                st.session_state["paper_analyzed"] = True
                st.rerun()
            else:
                with placeholder.container():
                    st.error(f"获取分析结果失败：{result['detail']}")
            return

        if status == "failed":
            with placeholder.container():
                st.error(f"分析失败：{message}")
            if st.button("🔄 上传新论文", use_container_width=True):
                session.reset_analysis()
                st.rerun()
            return

        # 未完成 → 等待后继续轮询
        time.sleep(POLL_INTERVAL)

    with placeholder.container():
        st.warning("分析超时，请稍后重试或检查后端状态。")
