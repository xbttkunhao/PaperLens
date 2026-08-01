"""Streamlit 前端入口。

运行方式：
    streamlit run frontend/app.py --server.port 8501

三态视图（由 session_state 驱动）：
1. 未上传 → 侧边栏 + 上传区（uploader）
2. 分析中 → 侧边栏 + 进度轮询（progress）
3. 已完成 → 侧边栏 + 结果展示（display）
"""

import streamlit as st

from engine.utils.logging import setup_logging
from frontend import styles
from frontend.components import display, progress, sidebar, uploader
from frontend.utils import session

# 前端日志（文件 + 控制台，幂等）
setup_logging("logs/frontend.log")

st.set_page_config(
    page_title="AI Paper Reading Assistant",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={
        "About": "AI 论文阅读助手：上传 PDF → 生成结构化笔记（摘要/贡献/流程图/公式/实验/审稿）。",
        "Get Help": "https://github.com/",
    },
)

# 初始化会话状态
session.init_state()

# 注入当前主题 CSS（根据 session_state["theme"] 切换）
styles.apply_theme()

# 侧边栏：配置（所有视图共用）
sidebar.render()

# 主区域：根据状态渲染不同视图（上传 / 多论文概览 / 单篇结果）
state = st.session_state
papers = state.get("papers", [])
active_paper = session.get_active_paper()

if active_paper is not None:
    display.render(active_paper.get("result", {}) or {}, active_paper)
elif papers:
    progress.render()
else:
    uploader.render()
