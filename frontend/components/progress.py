"""分析进度 overview 组件：论文任务列表 + 各进度轮询 + 查看结果入口。

多论文并行：轮询所有未终态论文的状态，完成的论文可立即点击"查看结果"，
无需等待其他论文完成。
"""

import time

import streamlit as st

from frontend.utils import session
from frontend.utils.api_client import get_client

POLL_INTERVAL = 2.0  # 轮询间隔（秒）

# 状态 -> (图标, 显示文案)
_STATUS_META = {
    "pending": ("🕐", "排队中"),
    "analyzing": ("⏳", "分析中"),
    "complete": ("✅", "已完成"),
    "failed": ("❌", "失败"),
}


def _refresh_statuses(client, papers: list[dict]) -> list[dict]:
    """刷新未终态论文的状态，返回仍未完成的论文列表。"""
    unfinished = []
    for p in papers:
        if p.get("status") in ("complete", "failed"):
            continue
        pid = p.get("paper_id")
        if not pid:
            continue
        status_data = client.get_analysis_status(pid)
        if "error" in status_data:
            p["status"] = "failed"
            p["message"] = f"查询失败：{status_data['detail']}"
        else:
            p["status"] = status_data.get("status", "pending")
            p["progress"] = status_data.get("progress", 0.0)
            p["message"] = status_data.get("message", "")
        if p["status"] not in ("complete", "failed"):
            unfinished.append(p)
    return unfinished


def render() -> None:
    """渲染论文任务列表（overview），轮询进度，提供查看结果入口。"""
    client = get_client()
    papers = st.session_state.get("papers", [])
    if not papers:
        st.warning("暂无分析任务")
        return

    st.subheader("📚 分析任务")

    # 1. 刷新各论文状态
    unfinished = _refresh_statuses(client, papers)

    # 2. 渲染列表
    for p in papers:
        status = p.get("status", "pending")
        icon, label = _STATUS_META.get(status, ("❓", status))
        filename = p.get("filename", "未知论文")
        pages = p.get("pages")

        with st.container(border=True):
            header = st.columns([4, 1])
            header[0].markdown(f"**{icon} {filename}**")
            if pages:
                header[1].caption(f"{pages} 页")

            if status == "analyzing":
                st.progress(
                    min(max(p.get("progress", 0.0), 0.0), 1.0),
                    text=p.get("message", "分析中..."),
                )
            elif status == "complete":
                st.caption("✅ 分析完成")
                if st.button("📊 查看结果", key=f"view_{p['paper_id']}", type="primary"):
                    result = client.get_analysis_result(p["paper_id"])
                    if "error" not in result:
                        p["result"] = result
                    else:
                        p["message"] = f"获取结果失败：{result['detail']}"
                    st.session_state["active_paper_id"] = p["paper_id"]
                    st.rerun()
            elif status == "failed":
                st.error(p.get("message", "分析失败"))
            else:
                st.caption(f"{label}（{p.get('message', '')}）")

    # 3. 底部操作
    st.divider()
    if st.button("🔄 上传新论文", use_container_width=True):
        session.reset_analysis()
        st.rerun()

    # 4. 有未完成论文 → 继续轮询
    if unfinished:
        time.sleep(POLL_INTERVAL)
        st.rerun()
