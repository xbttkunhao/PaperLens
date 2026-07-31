"""Streamlit 前端入口。

运行方式：
    streamlit run frontend/app.py --server.port 8501
"""

import streamlit as st

from frontend.utils import session
from frontend.components import sidebar, uploader, display

st.set_page_config(
    page_title="AI Paper Reading Assistant",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded",
)

# 初始化会话状态
session.init_state()

# 侧边栏：配置
sidebar.render()

# 主区域：根据状态渲染不同视图
state = st.session_state

if not state.get("paper_analyzed"):
    uploader.render()
else:
    display.render(state.get("analysis_result", {}))
