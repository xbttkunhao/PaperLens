"""前端主题系统：5 款可切换的视觉风格。

实现方式：Streamlit 运行时无法切换 config.toml 主题，改用动态 CSS 注入——
在 :root 覆盖 Streamlit 的主题 CSS 变量（--primary-color 等），并对
内容容器（app 背景 / 侧边栏 / 标题 / 信息框等）施加显式样式。

供用户挑选的 5 款风格：
1. light  纯净白      —— 简洁明亮，蓝色强调
2. dark   深空暗黑    —— 深色底，紫红强调（默认）
3. paper  暖纸墨韵    —— 米黄底 + 衬线字体，学术书卷感
4. neon   科技霓虹    —— 近黑蓝底 + 霓虹绿，等宽字体
5. mint   清新薄荷    —— 浅薄荷绿 + 翡翠强调，柔和自然
"""

from __future__ import annotations

import streamlit as st

# ---------------------------------------------------------------------------
# 主题定义
# ---------------------------------------------------------------------------
# 字体族
FONT_SANS = '-apple-system, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif'
FONT_SERIF = 'Georgia, "Times New Roman", "Songti SC", "SimSun", serif'
FONT_MONO = '"JetBrains Mono", "Cascadia Code", Consolas, "Courier New", monospace'


def _theme(
    label: str,
    icon: str,
    *,
    bg: str,
    bg_gradient: str,
    text: str,
    heading: str,
    accent: str,
    secondary_bg: str,
    sidebar_bg: str,
    border: str,
    font: str,
    font_size: str,
    extra_css: str = "",
) -> dict:
    """构造主题定义。"""
    return {
        "label": label,
        "icon": icon,
        "bg": bg,
        "bg_gradient": bg_gradient,
        "text": text,
        "heading": heading,
        "accent": accent,
        "secondary_bg": secondary_bg,
        "sidebar_bg": sidebar_bg,
        "border": border,
        "font": font,
        "font_size": font_size,
        "extra_css": extra_css,
    }


THEMES: dict[str, dict] = {
    "light": _theme(
        "纯净白", "☀️",
        bg="#FFFFFF",
        bg_gradient="linear-gradient(180deg, #F8FAFC 0%, #FFFFFF 100%)",
        text="#1F2937",
        heading="#111827",
        accent="#2563EB",
        secondary_bg="#F3F4F6",
        sidebar_bg="#F9FAFB",
        border="#E5E7EB",
        font=FONT_SANS,
        font_size="1.02rem",
        extra_css="""
            /* 圆润卡片感的信息框 */
            [data-testid="stAlert"] { border-radius: 12px; }
            .stApp header { border-bottom: 1px solid #E5E7EB; }
        """,
    ),
    "dark": _theme(
        "深空暗黑", "🌌",
        bg="#0E1117",
        bg_gradient="linear-gradient(180deg, #0E1117 0%, #161923 100%)",
        text="#FAFAFA",
        heading="#FFFFFF",
        accent="#7C3AED",
        secondary_bg="#262730",
        sidebar_bg="#161923",
        border="#2A2D3A",
        font=FONT_SANS,
        font_size="1.02rem",
        extra_css="""
            [data-testid="stAlert"] { border-radius: 12px; }
        """,
    ),
    "paper": _theme(
        "暖纸墨韵", "📜",
        bg="#FDF6E3",
        bg_gradient="linear-gradient(180deg, #FBF3DE 0%, #FDF6E3 100%)",
        text="#3E2723",
        heading="#2D1A11",
        accent="#B45309",
        secondary_bg="#F7EED9",
        sidebar_bg="#FBF3DE",
        border="#E8DCC2",
        font=FONT_SERIF,
        font_size="1.08rem",
        extra_css="""
            h1, h2, h3, h4 { font-weight: 600; letter-spacing: 0.01em; }
            [data-testid="stMarkdownContainer"] blockquote {
                border-left: 3px solid #B45309; background: #FBF0D9;
            }
            [data-testid="stAlert"] {
                border-radius: 4px; border: 1px solid #E8DCC2;
            }
        """,
    ),
    "neon": _theme(
        "科技霓虹", "💠",
        bg="#0B0F19",
        bg_gradient="radial-gradient(ellipse at 20% 0%, #16203A 0%, #0B0F19 60%)",
        text="#E2E8F0",
        heading="#F8FAFC",
        accent="#00FF9C",
        secondary_bg="#111827",
        sidebar_bg="#0B0F19",
        border="#1E293B",
        font=FONT_MONO,
        font_size="0.98rem",
        extra_css="""
            h1, h2, h3 { text-shadow: 0 0 12px rgba(0, 255, 156, 0.25); }
            [data-testid="stAlert"] {
                border: 1px solid #00FF9C33; border-radius: 6px;
                background: #00FF9C0D;
            }
            .stProgress > div > div > div { background: linear-gradient(90deg,#00FF9C,#22D3EE); }
        """,
    ),
    "mint": _theme(
        "清新薄荷", "🌿",
        bg="#F0FDF4",
        bg_gradient="linear-gradient(180deg, #ECFDF5 0%, #F0FDF4 100%)",
        text="#14532D",
        heading="#064E3B",
        accent="#10B981",
        secondary_bg="#DCFCE7",
        sidebar_bg="#ECFDF5",
        border="#D1FAE5",
        font=FONT_SANS,
        font_size="1.02rem",
        extra_css="""
            [data-testid="stAlert"] { border-radius: 14px; }
            .stApp header { border-bottom: 1px solid #D1FAE5; }
        """,
    ),
}

# 侧边栏选择器选项（key, label）
THEME_OPTIONS: list[tuple[str, str]] = [
    (key, f"{t['icon']} {t['label']}") for key, t in THEMES.items()
]

DEFAULT_THEME = "dark"


# ---------------------------------------------------------------------------
# CSS 构建与注入
# ---------------------------------------------------------------------------
def build_theme_css(theme_key: str) -> str:
    """生成指定主题的完整 CSS 样式块。"""
    theme = THEMES.get(theme_key, THEMES[DEFAULT_THEME])

    css = f"""
<style>
/* 覆盖 Streamlit 主题 CSS 变量（驱动按钮、输入框等组件配色） */
:root, [data-testid="stAppViewContainer"] {{
  --primary-color: {theme['accent']};
  --background-color: {theme['bg']};
  --secondary-background-color: {theme['secondary_bg']};
  --text-color: {theme['text']};
  --font: {theme['font']};
  color: {theme['text']};
}}

/* 页面背景与字体 */
[data-testid="stAppViewContainer"] {{
  background: {theme['bg_gradient']};
  color: {theme['text']};
  font-family: {theme['font']};
  font-size: {theme['font_size']};
}}
[data-testid="stHeader"] {{
  background: transparent;
}}
[data-testid="stSidebar"] {{
  background: {theme['sidebar_bg']};
  border-right: 1px solid {theme['border']};
}}

/* 标题与正文配色 */
h1, h2, h3, h4 {{
  color: {theme['heading']} !important;
}}
[data-testid="stMarkdownContainer"] {{
  color: {theme['text']};
}}
[data-testid="stCaptionContainer"], .stCaption {{
  color: {theme['text']}aa;
}}

/* 分隔线 */
hr {{
  border-color: {theme['border']} !important;
}}

/* 信息框 */
[data-testid="stAlert"] {{
  background-color: {theme['secondary_bg']};
  border: 1px solid {theme['border']};
  color: {theme['text']};
}}

/* 进度条 */
.stProgress > div > div > div {{
  background: {theme['accent']};
}}

/* 主内容区留白 */
.block-container {{
  padding-top: 2rem;
  max-width: 1100px;
}}

{theme['extra_css']}
</style>
"""
    return css


def apply_theme(theme_key: str | None = None) -> None:
    """注入主题 CSS。theme_key 缺省时从 session_state 读取。"""
    key = theme_key or st.session_state.get("theme", DEFAULT_THEME)
    st.markdown(build_theme_css(key), unsafe_allow_html=True)
