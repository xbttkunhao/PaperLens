# AI Paper Reading Assistant 📄

AI 论文阅读助手：上传论文 PDF → 自动生成结构化笔记 → 提取关键公式 → 生成 related work → 帮助写 review。

参考 **NotebookLM / SciSpace / Explainpaper**，做一个小而精的本地版本。

## ✨ 功能特性

上传论文 PDF 后自动输出：

- 📝 **论文摘要** — 200-300 字精炼总结
- ⭐ **核心贡献** — 3-5 条核心贡献要点
- 🧭 **方法流程图** — Mermaid 流程图
- ∑ **关键公式解释** — 公式的通俗解释与变量定义
- 📊 **实验结果总结** — 实验设置、指标、结论
- ❓ **Reviewer 问题** — 5-8 个批判性审稿问题

全部结果可导出为 Markdown / JSON。

## 🏗️ 技术栈与架构

| 层 | 技术 |
|----|------|
| 后端 | Python + FastAPI |
| PDF 解析 | pymupdf + marker |
| LLM | 8 家 Provider（DeepSeek / OpenAI / Claude / Kimi / 智谱 / 通义千问 / Groq / Ollama） |
| 前端 | Streamlit |

```
Frontend (Streamlit :8501)  →  Backend (FastAPI :8000)  →  Engine (纯 Python 模块)
      api_client.py                services/* 薄路由层          pdf_parser + llm
```

三层职责分离：Engine 层纯 Python、无 Web 依赖，可独立测试、可被任何前端复用；Backend 为薄路由层；未来升级 Web 付费服务时只需替换 Frontend。

## 📦 安装

### 环境要求

- Python 3.11+
- 建议使用虚拟环境

### 安装步骤

```bash
# 1. 克隆/进入项目目录
cd AI文献阅读

# 2. 创建虚拟环境
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

# 3. 安装依赖
pip install -r requirements.txt

# 4. 配置环境变量（可选，Key 也可在前端侧边栏直接输入）
cp .env.example .env
# 编辑 .env，填入你的 API Key

# 5. 安装测试 fixture（生成示例论文，用于测试 / 示例按钮）
python tests/make_fixture.py

# 6. 可选：安装 marker（增强 PDF 解析，依赖 PyTorch ~2GB）
# pip install marker-pdf
```

## 🚀 使用

```bash
# 一键启动（FastAPI + Streamlit）
python run.py

# 或分别启动
uvicorn backend.main:app --reload --port 8000        # 后端
streamlit run frontend/app.py --server.port 8501     # 前端
```

访问 http://localhost:8501 使用。

1. 在侧边栏选择 **Provider**（DeepSeek / OpenAI / Claude / Kimi / 智谱 / 通义千问 / Groq / Ollama），输入对应 API Key，点击"🔌 测试连接"
2. 在"🎨 主题"下拉选择界面风格（5 款可切换）
3. 选择**模型**（Provider 预设列表，可"✨ 自定义..."手动输入），勾选要生成的分析类型（默认全选）
4. **可多选上传多篇论文 PDF**（或点击"📎 加载示例论文"），点击"开始分析"
5. 概览视图实时查看各篇进度（最多 N 篇并行，默认 3），**先完成的论文可先点"查看结果"**
6. 在 5 个 Tab 中查看结果（数学公式经 KaTeX 渲染），导出 Markdown / JSON
7. 点击"🔄 上传新论文"或"← 返回论文列表"继续

> 数学显示：LLM 以 `$...$` 形式输出公式，前端 KaTeX 渲染。若已有分析结果显示为裸符号（旧提示词生成），重新分析即可。

## ⚙️ 配置参考

`cp .env.example .env` 后按需修改：

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `DEEPSEEK_API_KEY` | 空 | DeepSeek API Key（也可在前端输入） |
| `OPENAI_API_KEY` | 空 | OpenAI API Key（也可在前端输入） |
| `ANTHROPIC_API_KEY` | 空 | Claude API Key（也可在前端输入） |
| `MOONSHOT_API_KEY` | 空 | Kimi API Key（也可在前端输入） |
| `ZHIPU_API_KEY` | 空 | 智谱 API Key（也可在前端输入） |
| `DASHSCOPE_API_KEY` | 空 | 通义千问 API Key（也可在前端输入） |
| `GROQ_API_KEY` | 空 | Groq API Key（也可在前端输入） |
| `DEFAULT_MODEL` | `deepseek` | 默认 Provider |
| `API_PORT` | `8000` | 后端端口 |
| `MAX_FILE_SIZE_MB` | `50` | 上传 PDF 大小限制 |
| `MAX_PARALLEL_ANALYSES` | `3` | 同时并行分析的任务数上限（1-5） |
| `CORS_ORIGINS` | `localhost:8501,...` | 允许的跨域来源（逗号分隔） |
| `STREAMLIT_PORT` | `8501` | 前端端口 |

### 支持的 LLM Provider

| Provider | 说明 | 默认模型 |
|----------|------|---------|
| DeepSeek | 国产推理模型 | `deepseek-v4-flash` |
| OpenAI | GPT 系列 | `gpt-5.4-mini` |
| Claude | Anthropic 系列 | `claude-sonnet-5` |
| Kimi（月之暗面） | 长上下文 | `kimi-k2.6` |
| 智谱 GLM | 含免费 Flash 模型 | `GLM-4.7-Flash` |
| 通义千问 | 阿里百炼 | `qwen3.6-plus` |
| Groq | 极速推理（Llama/Qwen 等开源模型） | `llama-3.1-8b-instant` |
| Ollama（本地） | 本地运行开源模型，免 API Key | `llama3.1:8b` |

模型下拉栏内置各 Provider 常见模型，选项更新不及时可选择"✨ 自定义..."手动输入模型 ID。

> **API Key 安全**：Key 通过前端请求体传给后端，不写入分析结果。前端会将侧边栏配置（含 API Key）保存在本地 `data/user_config.json` 以便下次打开自动加载——该文件已 gitignore，**不会进入 Git 仓库**，但属于明文存储，请勿分享该文件；换环境使用删除即可。

## 🔌 REST API

前缀 `/api/v1`（health 除外）。

| 方法 | 路径 | 请求体 | 响应 |
|------|------|--------|------|
| `POST` | `/api/v1/upload` | multipart 文件 | `{paper_id, filename, pages}` |
| `POST` | `/api/v1/analyze/{paper_id}` | `{provider, api_key, model?, options?}` | `{task_id, paper_id, status}` |
| `GET` | `/api/v1/analyze/{paper_id}/status` | — | `{paper_id, status, progress, message}` |
| `GET` | `/api/v1/analyze/{paper_id}/result` | — | `AnalysisResult` |
| `DELETE` | `/api/v1/analyze/{paper_id}` | — | `{deleted: true}` |
| `GET` | `/api/health` | — | `{status: "ok"}` |

`status` 取值：`pending → analyzing → complete / failed`。错误统一返回 `{error, detail}`。

## 🧪 测试

```bash
# 全量测试（55+ 用例，含 mock LLM，不消耗 API）
pytest

# 单独运行某个测试文件
pytest tests/test_api.py -q
pytest tests/test_llm_analyzer.py -q
```

## 🔍 常见问题排查（FAQ）

| 问题 | 排查 |
|------|------|
| `pymupdf` 导入失败 | 执行 `pip install pymupdf` |
| 前端"无法连接后端" | 确认已运行 `python run.py`；后端 health：`curl localhost:8000/api/health` |
| 分析报 `401 / invalid_api_key` | API Key 无效，检查侧边栏或 `.env` 中的 Key |
| 分析报 `failed` 且 message 含 `401` | 同上——Key 错误会在分析时暴露 |
| 分析超时 | 后端会在分析中限流时指数退避重试（最多 3 次）；过长的论文会被截断到上下文窗口一半 |
| 上传 PDF 后"无可提取文本" | 可能是扫描件（无文本层），请提供 OCR 版本 |
| 结果中某类为空 | 该类型分析任务失败被容错跳过；可在"原始数据"Tab 查看具体错误 |
| 示例论文按钮不可用 | 先运行 `python tests/make_fixture.py` 生成示例 |

## 📁 项目结构

```
├── backend/          # FastAPI 后端
│   ├── api/          # REST API 端点
│   ├── core/         # 配置与异常
│   ├── models/       # 请求/响应模型
│   └── services/     # PDF 服务 + 分析任务状态机
├── engine/           # 核心引擎（纯 Python）
│   ├── pdf_parser/   # PDF 解析（extractor/structure/formula/chunker）
│   ├── llm/          # LLM 分析引擎（base/deepseek/claude/prompts/analyzer）
│   └── utils/        # 通用工具（JSON 容错解析等）
├── frontend/         # Streamlit 前端
│   ├── components/   # sidebar/uploader/progress/display
│   └── utils/        # api_client + session 状态管理
├── tests/            # 测试套件（55+ 用例）
├── data/             # 运行时数据（gitignored）
├── run.py            # 一键启动脚本
├── requirements.txt
└── pyproject.toml
```

## 👨‍💻 开发指南

```bash
# 1. 安装开发依赖（pytest / pytest-asyncio / httpx）
pip install -e ".[dev]"

# 2. 运行测试
pytest

# 3. 启动开发（后端热重载 + 前端）
uvicorn backend.main:app --reload --port 8000
streamlit run frontend/app.py --server.port 8501
```

### 如何新增一个分析类型

1. `engine/llm/prompts.py` 新增 `XXX_PROMPT` 模板
2. `engine/llm/analyzer.py` 注册 `_STAGE_KEYS` + `_build_task_coro` + `_apply_result`
3. `backend/models/request.py` 的 `AnalysisOptions` 加对应 bool 字段
4. `frontend/components/sidebar.py` 的 `ANALYSIS_OPTIONS` 加开关

### 如何新增 LLM Provider

1. 继承 `engine/llm/base.py` 的 `BaseLLMProvider` 实现接口
2. 在 `base.create_provider()` 工厂注册名称

## 📋 开发规划

| 阶段 | 内容 | 预计时间 | 状态 |
|------|------|---------|------|
| 1 | 项目基础搭建 | 第 1-2 天 | ✅ |
| 2 | PDF 解析模块 | 第 3-7 天 | ✅ |
| 3 | LLM 分析引擎 | 第 8-14 天 | ✅ |
| 4 | Backend API | 第 15-17 天 | ✅ |
| 5 | 前端界面 | 第 18-22 天 | ✅ |
| 6 | 集成测试与打磨 | 第 23-28 天 | ✅ |

## 📊 性能与限制

- **论文长度**：MVP 使用截断策略（超过上下文窗口一半的内容会被截断），建议解析 50 页以内论文以获得完整分析
- **分析时间**：取决于 LLM 响应速度，通常 30 秒 - 3 分钟（6 类任务并行）
- **扫描件**：无文本层的 PDF 无法提取内容，需 OCR 版本（marker 安装后支持）
- **语言**：Prompt 模板面向中英文论文优化

## 🔒 隐私

- 本项目本地运行，API Key 由用户自带，仅保存在本地 `data/user_config.json`（已 gitignore，不入库）
- 论文文件与分析结果仅保存在本地 `data/` 目录（已 gitignore，不入库）
- `data/`、`logs/` 均已被 Git 忽略：clone 仓库不会包含任何用户数据

## 📄 许可证

MIT
