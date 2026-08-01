# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 新会话快速上手（先读这里）

1. **先读本地文件 `开发日志.md`** 了解最新进展（最近的补充功能与修复）。注：`开发日志.md` 等内部开发文档仅存在于本地，不随开源仓库分发。
2. 再读本文件了解项目约定。
3. 当前状态：**Phase 1-6（MVP）已全部完成**，另有补充功能（主题/多 PDF/日志/数学修复/原文引用等，见下）。
4. **测试 100 个全部通过**（`pytest`）。

---

## Project Overview

**AI Paper Reading Assistant** — 上传论文 PDF → 自动解析 → LLM 分析 → 输出结构化笔记（摘要、核心贡献、方法流程图、公式解释、实验结果、审稿问题）。

参考 NotebookLM / SciSpace / Explainpaper，做"小而精"的本地版本。用户自带 API Key（DeepSeek / Claude）。

## 常用命令

```bash
# 安装依赖
pip install -r requirements.txt

# 一键启动（FastAPI 后端 + Streamlit 前端）
python run.py

# 分别启动
uvicorn backend.main:app --reload --port 8000     # 后端
streamlit run frontend/app.py --server.port 8501  # 前端

# 运行测试
pytest
pytest tests/test_api.py -k health    # 运行单个测试
pytest tests/test_api.py::test_health_check  # 精确运行某个测试

# 生成测试 fixture（示例论文，供测试/示例按钮用）
python tests/make_fixture.py
```

## 架构

三层架构，各层职责分离：

```
Frontend (Streamlit :8501) → Backend (FastAPI :8000) → Engine (纯 Python 模块)
```

- **`engine/`** — 核心引擎，纯 Python、无 Web 依赖。**这是项目的核心资产**，可独立测试、可被任何前端复用。
  - `pdf_parser/` — PDF 解析（pymupdf + marker）。公开 API：`parse_pdf() -> ParsedDocument`
  - `llm/` — LLM 分析编排。公开 API：`analyze_paper() -> AnalysisResult`；Provider 工厂：`create_provider("deepseek"|"claude", api_key)`
  - `utils/` — `text_utils.py`（JSON 容错解析、Mermaid 清洗、LLM 文本清洗）、`logging.py`（日志配置）
- **`backend/`** — FastAPI 薄路由层，验证输入、委托 engine、返回结构化 JSON。前缀 `/api/v1`。
  - `services/analysis_service.py` — 任务状态机 + **并发信号量**（多 PDF 并行上限）
- **`frontend/`** — Streamlit 应用，通过 `frontend/utils/api_client.py` 与后端通信。
  - `styles.py` — **5 款可切换主题**（动态 CSS 注入）
  - `components/progress.py` — 多论文概览视图（轮询 + 先完成先看）

**设计原则**：未来升级为 Web 付费服务时，engine 和 backend API 可直接复用，只需替换 frontend。

## 开发文档要求（强制）

**每次开发工作必须同步编写/更新开发文档，这是硬性要求：**

1. **新建文档**：每个阶段/大功能开始开发时，在项目根目录新建或更新 `开发日志.md`，记录：
   - 本次开发的目标与范围
   - 完成的功能与文件变更清单
   - 关键设计与技术决策
   - 测试结果与验证方式
   - 遇到的问题与解决方案
   - 下一步计划
2. **文档时机**：开发完成时立即写入，不拖延；文档与代码同时提交到 git。
3. **更新规划文档**：涉及架构变化时，同步更新本地文件 `项目文件结构与开发顺序.md` 和 `项目开发规划.md` 的相关章节（这两个文件为本地开发文档，不随仓库分发）。
4. **文档语言**：使用中文，结构清晰（Markdown 标题/列表/表格）。

> 任何新的 Claude Code 会话接手开发时，应先读 `开发日志.md` 了解最新进展，再读 CLAUDE.md 了解项目约定。

## 阶段开发状态

项目按本地规划文档 `项目开发规划.md` 分 6 阶段开发（MVP 已交付）：

| 阶段 | 内容 | 状态 |
|------|------|------|
| 1 | 项目基础搭建 | ✅（骨架、配置、health check） |
| 2 | PDF 解析模块 | ✅（extractor/structure/formula/chunker + 17 测试） |
| 3 | LLM 分析引擎 | ✅（base/deepseek/claude/prompts/analyzer + 24 测试） |
| 4 | Backend API | ✅（services + 5 端点 + 40 测试） |
| 5 | 前端界面 | ✅（api_client + 组件 + app.py + 55 测试） |
| 6 | 集成测试与打磨 | ✅（README/主题/示例按钮/空文本检测 + 67 测试） |

**MVP 已完整交付**（Phase 1-6 ✅）：上传 PDF → 解析 → LLM 分析 → 前端展示 → 导出，全链路可用。

### 近期补充功能（Phase 6 之后，见开发日志）

| 功能 | 说明 | 关键文件 |
|------|------|---------|
| 8 家 LLM Provider | DeepSeek/OpenAI/Claude/Kimi/智谱/通义/Groq/Ollama 注册表驱动，OpenAI 兼容类一实现全覆盖；前端 Key 折叠 + 模型下拉（含自定义） | `engine/llm/provider_config.py`、`openai_compatible.py`、`sidebar.py` |
| 数学渲染全覆盖 | 所有文本段落自动包裹裸数学（LaTeX 命令/希腊字母）为 `$...$`；导出 Markdown 同为 `$...$` 格式 | `text_utils.py`（`ensure_latex_math`）、`display.py` |
| 原文引用 | 摘要/贡献带原文出处（expander 展开原文句子 + 页码），LLM 输出 quote → 后处理匹配定位页码；`[§N]` 段落标记精确定位 | `analyzer.py`（SourceRef/_fill_pages）、`prompts.py`、`display.py` |
| 隐藏 Streamlit 元素 | 隐藏复制按钮/toast/装饰条/Running 指示器/页脚，页面无任何 Streamlit 提示与引导 | `styles.py` `_SHARED_CSS` |
| 配置记忆 | 主题/Provider/模型/API Key/分析选项 本地持久化（`data/user_config.json`，已 gitignore），启动自动加载，变化自动保存 | `frontend/utils/config_store.py` |
| 5 款主题 | 完全独立排版（极简/玻璃/纸墨/终端/杂志），侧边栏下拉切换 | `frontend/styles.py` |
| 多 PDF 并行 | 多选上传，后端信号量限并发（`max_parallel_analyses` 默认 3，1-5），先完成先看 | `analysis_service.py`、`progress.py` |
| 进度条单调 | 修复并行任务进度跳动 | `engine/llm/analyzer.py` |
| 数学渲染 | LLM 强制 `$...$`，前端 KaTeX 渲染 | `prompts.py`、`display.py` |
| 文本清洗 | `sanitize_llm_text`（防删除线）、`sanitize_mermaid`（防 Mermaid 语法错） | `engine/utils/text_utils.py` |
| 日志系统 | `setup_logging()`，后端 `logs/app.log`、前端 `logs/frontend.log` | `engine/utils/logging.py` |
| 按钮防重 | "开始分析"点击后禁用 + spinner | `uploader.py`、`session.py` |
| 隐藏 Streamlit 工具栏 | 隐藏右上角 Deploy/主菜单 | `styles.py` |

**当前测试总数：103 passed。**

## 关键约定

- **API Key 不存储**：用户自带 Key，每次请求从请求体传入（见 `backend/models/request.py`）。
- **marker 懒加载**：marker 依赖 PyTorch（~2GB），PDF 解析模块使用 lazy import，未安装时不应阻塞应用启动。
- **数据目录**：`data/`（uploads/outputs/fixtures）已被 gitignore，只保留 `.gitkeep`。
- **日志**：`logs/` 已 gitignore。后端 `logs/app.log`（启动即生成），前端 `logs/frontend.log`（浏览器打开后生成）。排查 bug 先看 app.log 的 ERROR/分析失败/Mermaid 关键字。
- **LLM 文本渲染约定（重要）**：LLM 生成的叙述文本在 `st.markdown` 前**必须**过 `sanitize_llm_text()`（保护 `$...$`、转义裸 `~` 防删除线）；Mermaid 流程图渲染前**必须**过 `sanitize_mermaid()`（标签特殊字符加引号）。
- **API 契约**（Phase 4 实现）：
  ```
  POST   /api/v1/upload               → { paper_id, filename, pages }
  POST   /api/v1/analyze/{pid}        → { task_id, status }
  GET    /api/v1/analyze/{pid}/status → { status, progress, message }
  GET    /api/v1/analyze/{pid}/result → AnalysisResult
  DELETE /api/v1/analyze/{pid}        → { deleted: true }
  ```
  状态机：`pending → analyzing → complete / failed`；`status` 错误返回 `{error, detail}`。

## 核心数据模型

- `ParsedDocument`（`engine/pdf_parser/extractor.py`）：解析出的论文全文、章节、公式、图表、分块，含 `to_dict()`。
- `AnalysisResult`（`engine/llm/analyzer.py`）：六类分析输出的统一载体，含 `to_dict()`。
- 前端多论文状态：`session_state["papers"]`（论文条目列表）+ `active_paper_id`（当前查看）。

## 已知的坑（开发时注意）

1. **Provider 状态约定**：session_state 用 `provider`（名字）+ `model`（模型名）+ `api_keys`（dict，provider 名 → Key）；**旧键 `deepseek_key`/`claude_key`/`model_override` 已废弃**，迁移逻辑在 `session._migrate_legacy_state`（勿删除）。新增 Provider 只需在 `engine/llm/provider_config.py` 加一条配置；Provider 切换时前端会重置 model 为默认值。
2. **`ensure_latex_math` 包裹规则**：渲染时自动包裹裸数学（LaTeX 命令/希腊字母）为 `$...$`；token 边界为空白/中文/标点，纯 ASCII 表达式（如 `Tc=107 K`）不包裹——由 Prompt 的 `$...$` 要求兜底。**改动 prompt 措辞时避免引入 `"公式"` 字样**（测试 Mock 关键词子串匹配会错配）。
2. **LLM JSON 反斜杠未转义**：`parse_json_response` 已修复 `\Delta` 类未转义反斜杠 + `ast.literal_eval` 单引号兜底；新增候选优先级在尾随逗号之后。
3. **原文引用页码是近似值**：`full_text` 无分页符，`_match_page` 按字符比例均分估算页码（"大致位置"级别）；`[§N]` 段落标记（LLM 在 quote 前缀）可精确取 chunk 的 `page_start`。旧分析结果无 evidence 字段，前端不渲染 expander。
2. **`EXPERIMENTS_PROMPT` 曾是 CS 领域专用**：已通用化，但注意论文为非 CS 学科时 LLM 可能返回空字段——现在会打 `logger.warning`（含原始返回），前端提示查看「原始数据」Tab 的 `raw_responses`。
3. **`asyncio.Semaphore` 绑定事件循环**：测试中每个 TestClient 是新 loop。`analysis_service._get_semaphore()` 检测 loop 变化自动重建；`_clean_service_state` fixture 会调 `reset_concurrency()`。
2. **Streamlit 脚本惰性执行**：前端 `setup_logging` 在浏览器打开页面时才生效，`logs/frontend.log` 不会在启动时立即出现——正常。
3. **`options` 合并**：`analyze_paper` 的 options 是"默认全 True + 覆盖"，只传 `{"summary": True}` 不会关闭其他任务（测试并发时需显式把其余设 False）。
4. **组件里 `from X import get_client`**：引用绑定在组件模块命名空间，AppTest 测试需逐一 patch 各组件模块的引用，而非 patch api_client 模块本身。
5. **AppTest 的 `upload(value, content)`**：value=文件名、content=字节；按钮按 label 查找而非下标。

## 测试

- 测试位于 `tests/`，用 Mock LLM Provider 避免真实 API 调用。
- PDF 解析测试依赖 `data/fixtures/sample_paper.pdf`（Phase 2 时添加，缺失时自动 skip）。
- 前后端通信测试用 FastAPI `TestClient`。
- 前端 UI 用 `streamlit.testing.AppTest`（内存执行 app.py，mock 各组件 get_client）。
- `conftest.py` 有 autouse fixture：引擎图片输出重定向到 tmp（防污染 data/）、`AnalysisService` 状态清理。
- 测试文件：`test_pdf_parser` / `test_llm_analyzer` / `test_text_utils` / `test_api` / `test_api_client` / `test_frontend_app`。
