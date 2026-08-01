"""前端主题系统：5 款完全独立的视觉风格。

与"换色"不同，每款主题拥有独立的 CSS 样式表（排版/容器/按钮/Tab/字体层级/背景纹理）
与独立的 hero 横幅 HTML，营造完全不同的页面感。

对比度保证：每款主题显式定义 背景色 + 文字色 与 按钮底色 + 按钮文字色 两对配对，
确保文字始终可读（杜绝"浅底白字"）。

切换方式：侧边栏紧凑下拉栏（st.selectbox），写入 session_state["theme"] 后 rerun。
"""

from __future__ import annotations

import streamlit as st

# ---------------------------------------------------------------------------
# 字体
# ---------------------------------------------------------------------------
FONT_SANS = '-apple-system, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif'
FONT_SERIF = 'Georgia, "Songti SC", "SimSun", "Times New Roman", serif'
FONT_MONO = '"Cascadia Code", "JetBrains Mono", Consolas, "Courier New", monospace'
FONT_DISPLAY = '"Playfair Display", Georgia, "Songti SC", serif'

# ---------------------------------------------------------------------------
# 5 款主题
# ---------------------------------------------------------------------------
THEMES: dict[str, dict] = {}

# ---- 1. 极简净白 Minimal Light ------------------------------------------
THEMES["light"] = {
    "label": "极简净白",
    "icon": "☀️",
    "hero": """
    <div class="hero hero-light">
      <div class="hero-kicker">AI PAPER READING ASSISTANT</div>
      <h1 class="hero-title">论文阅读助手</h1>
      <p class="hero-sub">上传论文 PDF，自动生成结构化阅读笔记</p>
    </div>
    """,
    "css": """
:root, [data-testid="stAppViewContainer"] {
  --bg: #F6F8FB;
  --text: #1A1D23;
  --heading: #0F1115;
  --accent: #2563EB;
  --on-accent: #FFFFFF;
  --secondary: #EEF1F6;
  --border: #E1E6EE;
}
[data-testid="stAppViewContainer"] { background: var(--bg); color: var(--text); font-family: SANS; }
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1.2rem; max-width: 940px; }

/* hero */
.hero-light { text-align: center; padding: 2.5rem 0 1rem; border-bottom: 1px solid var(--border); margin-bottom: 1.5rem; }
.hero-kicker { font-size: 0.78rem; letter-spacing: 0.22em; color: var(--accent); text-transform: uppercase; font-weight: 600; }
.hero-title { font-size: 2.4rem; font-weight: 700; margin: 0.4rem 0 0.3rem; color: var(--heading); }
.hero-sub { color: #5B6472; font-size: 1rem; margin: 0; }

h1,h2,h3,h4 { color: var(--heading) !important; }
[data-testid="stMarkdownContainer"] { color: var(--text); }
[data-testid="stCaptionContainer"] { color: #5B6472; }

/* 按钮：白字深蓝底，圆角胶囊 */
[data-testid="stBaseButton-primary"] button,
[data-testid="stBaseButton-secondary"] button {
  background: var(--accent) !important;
  color: var(--on-accent) !important;
  border: none !important;
  border-radius: 999px !important;
  font-weight: 600;
  box-shadow: 0 1px 3px rgba(37,99,235,.35);
}
[data-testid="stBaseButton-primary"] button:hover { filter: brightness(1.08); }

/* 信息框：白卡片 + 柔和阴影 */
[data-testid="stAlert"] {
  background: #FFFFFF !important; color: var(--text) !important;
  border: 1px solid var(--border) !important; border-radius: 12px !important;
  box-shadow: 0 2px 8px rgba(15,23,42,.06);
}

/* Tab：下划线风格 */
[data-baseweb="tab-list"] { gap: 1.2rem; border-bottom: 1px solid var(--border); }
[data-baseweb="tab"] { color: #5B6472; font-weight: 500; }
[data-baseweb="tab"][aria-selected="true"] { color: var(--accent) !important; }

/* 进度条 */
.stProgress > div > div > div { background: var(--accent) !important; }

/* 侧边栏 */
[data-testid="stSidebar"] { background: #FFFFFF !important; border-right: 1px solid var(--border); }
""",
}

# ---- 2. 玻璃深空 Glass Dark ----------------------------------------------
THEMES["dark"] = {
    "label": "玻璃深空",
    "icon": "🌌",
    "hero": """
    <div class="hero hero-dark">
      <h1 class="hero-title">AI 论文阅读助手</h1>
      <p class="hero-sub">在深空之中，读懂每一篇论文</p>
    </div>
    """,
    "css": """
:root, [data-testid="stAppViewContainer"] {
  --bg: #0B0F1A;
  --text: #E6E9F0;
  --heading: #FFFFFF;
  --accent: #6D28D9;
  --on-accent: #FFFFFF;
  --secondary: rgba(255,255,255,0.06);
  --border: rgba(255,255,255,0.12);
}
[data-testid="stAppViewContainer"] {
  background: radial-gradient(ellipse at 15% -10%, #1E1B4B 0%, transparent 55%),
              radial-gradient(ellipse at 100% 110%, #312E81 0%, transparent 50%),
              var(--bg);
  color: var(--text); font-family: SANS;
}
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1.2rem; max-width: 1000px; }

/* hero：渐变文字 + 辉光 */
.hero-dark { text-align: center; padding: 3rem 0 1.2rem; margin-bottom: 1rem; }
.hero-title {
  font-size: 2.6rem; font-weight: 700; margin: 0 0 0.5rem;
  background: linear-gradient(90deg,#A78BFA,#60A5FA,#22D3EE);
  -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent;
}
.hero-sub { color: #94A3B8; margin: 0; letter-spacing: 0.05em; }

h1,h2,h3,h4 { color: var(--heading) !important; }
[data-testid="stMarkdownContainer"] { color: var(--text); }

/* 按钮：渐变发光 */
[data-testid="stBaseButton-primary"] button,
[data-testid="stBaseButton-secondary"] button {
  background: linear-gradient(135deg,#6D28D9,#4338CA) !important;
  color: var(--on-accent) !important;
  border: 1px solid rgba(255,255,255,0.18) !important;
  border-radius: 10px !important;
  font-weight: 600;
  box-shadow: 0 0 16px rgba(109,40,217,0.45);
}
[data-testid="stBaseButton-primary"] button:hover { box-shadow: 0 0 26px rgba(109,40,217,0.7); }

/* 信息框：玻璃拟态 */
[data-testid="stAlert"] {
  background: rgba(255,255,255,0.06) !important;
  color: var(--text) !important;
  border: 1px solid rgba(255,255,255,0.14) !important;
  border-radius: 14px !important;
  backdrop-filter: blur(8px);
}

/* Tab：胶囊标签 */
[data-baseweb="tab-list"] { gap: 0.4rem; }
[data-baseweb="tab"] {
  background: rgba(255,255,255,0.06); border-radius: 999px !important;
  color: #CBD5E1; padding: 0.3rem 1rem; margin: 0.2rem 0;
}
[data-baseweb="tab"][aria-selected="true"] { background: var(--accent) !important; color: #fff !important; }

.stProgress > div > div > div { background: linear-gradient(90deg,#A78BFA,#22D3EE) !important; }

[data-testid="stSidebar"] { background: rgba(255,255,255,0.04) !important; border-right: 1px solid var(--border); }
[data-testid="stSidebar"] .stMarkdown { color: var(--text); }
""",
}

# ---- 3. 学术纸墨 Academic Paper -------------------------------------------
THEMES["paper"] = {
    "label": "学术纸墨",
    "icon": "📜",
    "hero": """
    <div class="hero hero-paper">
      <div class="hero-meta">AI 论文阅读助手 · 学术笔记</div>
      <h1 class="hero-title">论 文 阅 读 助 手</h1>
      <p class="hero-sub">—— 精读、结构、批判 ——</p>
    </div>
    """,
    "css": """
:root, [data-testid="stAppViewContainer"] {
  --bg: #EFE7D8;
  --text: #2B2520;
  --heading: #7A1F1F;
  --accent: #7A1F1F;
  --on-accent: #FDFBF7;
  --secondary: #F1E9DA;
  --border: #D8CDB8;
}
[data-testid="stAppViewContainer"] { background: var(--bg); color: var(--text); font-family: SERIF; }
[data-testid="stHeader"] { background: transparent; }

/* 主内容呈现为一张"纸张" */
.block-container {
  background: #FDFBF7; max-width: 860px; margin-top: 2rem; margin-bottom: 2rem;
  padding: 3rem 3.5rem !important;
  box-shadow: 0 6px 24px rgba(74,55,32,0.18);
  border-radius: 2px; border-top: 4px solid #7A1F1F;
}

/* hero：论文题名页风格 */
.hero-paper { text-align: center; padding: 1.5rem 0 2rem; border-bottom: 1px solid var(--border); margin-bottom: 1.8rem; }
.hero-meta { font-size: 0.85rem; letter-spacing: 0.35em; color: #8A7A63; text-transform: uppercase; }
.hero-title { font-family: SERIF; font-size: 2.1rem; font-weight: 700; color: var(--heading); margin: 0.8rem 0 0.4rem; letter-spacing: 0.12em; }
.hero-sub { font-style: italic; color: #6B5D48; margin: 0; }

h1,h2,h3,h4 { color: var(--heading) !important; font-family: SERIF; }
[data-testid="stMarkdownContainer"] { color: var(--text); line-height: 1.9; text-align: justify; }

/* 按钮：方角印章风 */
[data-testid="stBaseButton-primary"] button,
[data-testid="stBaseButton-secondary"] button {
  background: var(--accent) !important;
  color: var(--on-accent) !important;
  border: 1px solid #5F1818 !important;
  border-radius: 2px !important;
  font-family: SERIF; letter-spacing: 0.05em;
}

/* 信息框：纸页批注感 */
[data-testid="stAlert"] {
  background: var(--secondary) !important; color: var(--text) !important;
  border-left: 4px solid var(--heading) !important; border-radius: 0 !important;
  font-family: SERIF;
}

/* Tab：章节目录感 */
[data-baseweb="tab-list"] { border-bottom: 1px solid var(--border); }
[data-baseweb="tab"] { font-family: SERIF; color: #6B5D48; letter-spacing: 0.04em; }
[data-baseweb="tab"][aria-selected="true"] { color: var(--heading) !important; font-weight: 700; }

.stProgress > div > div > div { background: var(--heading) !important; }

[data-testid="stSidebar"] { background: #F7F1E5 !important; border-right: 1px solid var(--border); }
""",
}

# ---- 4. 终端复古 Retro Terminal ------------------------------------------
THEMES["terminal"] = {
    "label": "终端复古",
    "icon": "💻",
    "hero": """
    <div class="hero hero-term">
      <div class="term-line"><span class="term-prompt">$</span> ai-paper-reader --analyze</div>
      <div class="term-cursor">▊</div>
    </div>
    """,
    "css": """
:root, [data-testid="stAppViewContainer"] {
  --bg: #0A0A0A;
  --text: #A9E8A0;
  --heading: #D8FFD0;
  --accent: #00E676;
  --on-accent: #002200;
  --secondary: #0F0F0F;
  --border: rgba(0,230,118,0.35);
}
[data-testid="stAppViewContainer"] {
  background:
    repeating-linear-gradient(0deg, rgba(0,230,118,0.025) 0 1px, transparent 1px 3px),
    var(--bg);
  color: var(--text); font-family: MONO;
}
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1.2rem; max-width: 1080px; }

/* hero：终端命令行 */
.hero-term {
  font-family: MONO; padding: 1rem 1.2rem; margin-bottom: 1.5rem;
  border: 1px solid var(--border); border-radius: 6px; background: #050505;
  display: flex; align-items: center; gap: 0.5rem;
}
.term-prompt { color: var(--accent); font-weight: 700; }
.term-line { color: var(--text); letter-spacing: 0.04em; }
.term-cursor { color: var(--accent); animation: blink 1s steps(1) infinite; }
@keyframes blink { 50% { opacity: 0; } }

h1,h2,h3,h4 { color: var(--heading) !important; font-family: MONO; letter-spacing: 0.02em; }
[data-testid="stMarkdownContainer"] { color: var(--text); font-family: MONO; }

/* 按钮：终端方块，悬停反色 */
[data-testid="stBaseButton-primary"] button,
[data-testid="stBaseButton-secondary"] button {
  background: var(--secondary) !important;
  color: var(--accent) !important;
  border: 1px solid var(--accent) !important;
  border-radius: 2px !important;
  font-family: MONO; letter-spacing: 0.06em;
}
[data-testid="stBaseButton-primary"] button:hover {
  background: var(--accent) !important; color: var(--on-accent) !important;
}

/* 信息框：终端输出块 */
[data-testid="stAlert"] {
  background: #050505 !important; color: var(--text) !important;
  border: 1px solid var(--border) !important; border-radius: 4px !important;
  font-family: MONO;
}
[data-testid="stAlert"]::before { content: "> "; color: var(--accent); }

/* Tab：方括号标签 */
[data-baseweb="tab"] { font-family: MONO; color: var(--text); border-radius: 0 !important; }
[data-baseweb="tab"][aria-selected="true"] { color: var(--accent) !important; text-shadow: 0 0 8px rgba(0,230,118,.5); }
[data-baseweb="tab"][aria-selected="true"]::before { content: "[ "; color: var(--accent); }
[data-baseweb="tab"][aria-selected="true"]::after { content: " ]"; color: var(--accent); }

.stProgress > div > div > div { background: var(--accent) !important; }

[data-testid="stSidebar"] { background: #0D0D0D !important; border-right: 1px solid var(--border); }
""",
}

# ---- 5. 杂志自然 Nature Magazine -----------------------------------------
THEMES["magazine"] = {
    "label": "杂志自然",
    "icon": "🌿",
    "hero": """
    <div class="hero hero-mag">
      <div class="hero-kicker">READ · UNDERSTAND · CRITIQUE</div>
      <h1 class="hero-title">论文阅读助手</h1>
      <div class="hero-rule"></div>
    </div>
    """,
    "css": """
:root, [data-testid="stAppViewContainer"] {
  --bg: #F4F6F0;
  --text: #22301F;
  --heading: #0E3B2E;
  --accent: #0E7C4F;
  --on-accent: #FFFFFF;
  --secondary: #E6EFE3;
  --border: #D3E0CF;
}
[data-testid="stAppViewContainer"] { background: var(--bg); color: var(--text); font-family: SANS; }
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1.2rem; max-width: 1180px; }

/* hero：编辑风格，大标题 + 色条 */
.hero-mag { padding: 2.2rem 0 1.6rem; margin-bottom: 1.4rem; }
.hero-kicker { font-family: SANS; font-size: 0.8rem; letter-spacing: 0.3em; color: var(--accent); text-transform: uppercase; font-weight: 700; }
.hero-title { font-family: DISPLAY; font-size: 3rem; font-weight: 800; color: var(--heading); margin: 0.4rem 0 0.6rem; }
.hero-rule { width: 90px; height: 6px; background: var(--accent); border-radius: 3px; }

h1,h2,h3 { color: var(--heading) !important; font-family: DISPLAY; letter-spacing: -0.01em; }
[data-testid="stMarkdownContainer"] { color: var(--text); line-height: 1.7; }

/* 按钮：大圆角绿色 */
[data-testid="stBaseButton-primary"] button,
[data-testid="stBaseButton-secondary"] button {
  background: var(--accent) !important;
  color: var(--on-accent) !important;
  border: none !important;
  border-radius: 14px !important;
  font-weight: 700; font-size: 1.02rem;
}

/* 信息框：左侧色条卡片 */
[data-testid="stAlert"] {
  background: #FFFFFF !important; color: var(--text) !important;
  border: none !important; border-left: 5px solid var(--accent) !important;
  border-radius: 8px !important; box-shadow: 0 2px 10px rgba(14,124,79,0.10);
}

/* Tab：绿色下划线 */
[data-baseweb="tab-list"] { border-bottom: 2px solid var(--border); gap: 1.5rem; }
[data-baseweb="tab"] { font-weight: 600; color: #5B6B57; }
[data-baseweb="tab"][aria-selected="true"] { color: var(--accent) !important; border-bottom: 3px solid var(--accent) !important; }

.stProgress > div > div > div { background: var(--accent) !important; }

[data-testid="stSidebar"] { background: #EDF2EA !important; border-right: 1px solid var(--border); }
""",
}

# 侧边栏下拉选项（key, label）
THEME_OPTIONS: list[tuple[str, str]] = [
    (key, f"{t['icon']} {t['label']}") for key, t in THEMES.items()
]

DEFAULT_THEME = "dark"


# ---------------------------------------------------------------------------
# 注入
# ---------------------------------------------------------------------------
# 共享补充 CSS：随各主题 CSS 变量自适配，保证上传区/信息框文字在深色主题下可读
_SHARED_CSS = """
/* 文件上传区：背景/边框/文字随主题变量 */
[data-testid="stFileUploaderDropzone"] {
  background: var(--bg) !important;
  border: 1.5px dashed var(--border) !important;
}
[data-testid="stFileUploaderDropzoneInstructions"] span,
[data-testid="stFileUploaderDropzoneInstructions"] small,
[data-testid="stFileUploaderDropzoneFileList"] p {
  color: var(--text) !important;
}
[data-testid="stFileUploaderDropzone"] button {
  background: var(--accent) !important;
  color: var(--on-accent) !important;
  border: none !important;
  font-weight: 600;
}

/* 信息框文字颜色兜底（st.info / st.warning / st.error） */
[data-testid="stAlert"] {
  color: var(--text) !important;
}

/* 隐藏右上角 Streamlit 工具栏：Deploy 按钮 + 主菜单（Apache 2.0，隐藏合规） */
[data-testid="stAppDeployButton"] {
  display: none !important;
}
[data-testid="stMainMenu"] {
  display: none !important;
}

/* ---- 隐藏其余 Streamlit 默认 UI 元素 ----
   用户要求页面不显示任何 Streamlit 提示/弹窗/元素/引导 */

/* 隐藏 st.code 代码块的复制按钮（根除"Copied"toast 源头） */
[data-testid="stCodeCopyButton"] {
  display: none !important;
}

/* 隐藏 Toast 通知容器（兜底：即使其他方式触发 toast 也不展示） */
[data-testid="stToastContainer"] {
  display: none !important;
}

/* 隐藏页面顶部彩色装饰条 */
#stDecoration {
  display: none !important;
}

/* 隐藏右下角 "Running..." 状态指示器 */
[data-testid="stStatusWidget"] {
  display: none !important;
}

/* 隐藏页面底部 "Made with Streamlit" 文字 */
footer {
  display: none !important;
}
"""


def build_theme_css(theme_key: str) -> str:
    """生成指定主题的完整 CSS（内联替换字体族变量 + 共享补充块）。"""
    theme = THEMES.get(theme_key, THEMES[DEFAULT_THEME])
    css = theme["css"]
    css = css.replace("SANS", FONT_SANS).replace("SERIF", FONT_SERIF).replace("MONO", FONT_MONO)
    css = css.replace("DISPLAY", FONT_DISPLAY)
    return f"<style>{css}\n{_SHARED_CSS}</style>"


def apply_theme(theme_key: str | None = None) -> None:
    """注入主题 CSS 与 hero 横幅。theme_key 缺省时从 session_state 读取。"""
    key = theme_key or st.session_state.get("theme", DEFAULT_THEME)
    theme = THEMES.get(key, THEMES[DEFAULT_THEME])
    st.markdown(build_theme_css(key), unsafe_allow_html=True)
    st.markdown(theme["hero"], unsafe_allow_html=True)
