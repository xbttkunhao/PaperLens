"""Streamlit 前端入口。

运行方式：
    streamlit run frontend/app.py --server.port 8501

三态视图（由 session_state 驱动）：
1. 未上传 → 侧边栏 + 上传区（uploader）
2. 分析中 → 侧边栏 + 进度轮询（progress）
3. 已完成 → 侧边栏 + 结果展示（display）
"""

import streamlit as st

from frontend.components import display, progress, sidebar, uploader
from frontend.utils import session

st.set_page_config(
    page_title="AI Paper Reading Assistant",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded",
)

# 初始化会话状态
session.init_state()

# 侧边栏：配置（所有视图共用）
sidebar.render()

# 主区域：根据状态渲染不同视图
state = st.session_state

if state.get("paper_analyzed"):
    display.render(state.get("analysis_result", {}))
elif state.get("paper_id"):
    progress.render(state["paper_id"])
else:
    uploader.render()
