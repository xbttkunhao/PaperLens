"""进度展示组件：实时状态、进度条、阶段标签。"""

import streamlit as st

# 分析阶段与对应进度
STAGES = [
    ("pending", "等待开始", 0.0),
    ("parsing", "解析 PDF...", 0.1),
    ("extracting", "提取公式...", 0.2),
    ("analyzing_summary", "生成摘要...", 0.3),
    ("analyzing_contributions", "提取贡献...", 0.45),
    ("analyzing_method", "生成流程图...", 0.6),
    ("analyzing_experiments", "总结实验...", 0.75),
    ("analyzing_reviewer", "生成审稿问题...", 0.9),
    ("complete", "完成", 1.0),
]


def render(status: str, message: str = "") -> None:
    """渲染进度条。"""
    progress = 0.0
    for stage, label, value in STAGES:
        if status == stage:
            progress = value
            st.progress(progress, text=label)
            break

    if message:
        st.caption(message)
