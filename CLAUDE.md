# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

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
```

## 架构

三层架构，各层职责分离：

```
Frontend (Streamlit :8501) → Backend (FastAPI :8000) → Engine (纯 Python 模块)
```

- **`engine/`** — 核心引擎，纯 Python、无 Web 依赖。**这是项目的核心资产**，可独立测试、可被任何前端复用。
  - `pdf_parser/` — PDF 解析（pymupdf + marker）。公开 API：`parse_pdf() -> ParsedDocument`
  - `llm/` — LLM 分析编排。公开 API：`analyze_paper() -> AnalysisResult`；Provider 工厂：`create_provider("deepseek"|"claude", api_key)`
- **`backend/`** — FastAPI 薄路由层，验证输入、委托 engine、返回结构化 JSON。前缀 `/api/v1`。
- **`frontend/`** — Streamlit 应用，通过 `frontend/utils/api_client.py` 与后端通信。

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
3. **更新规划文档**：涉及架构变化时，同步更新 [项目文件结构与开发顺序.md](项目文件结构与开发顺序.md) 和 [项目开发规划.md](项目开发规划.md) 的相关章节。
4. **文档语言**：使用中文，结构清晰（Markdown 标题/列表/表格）。

> 任何新的 Claude Code 会话接手开发时，应先读 `开发日志.md` 了解最新进展，再读 CLAUDE.md 了解项目约定。

## 阶段开发状态

项目按 [项目开发规划.md](项目开发规划.md) 分 6 阶段开发（当前目标 1 个月 MVP）：

| 阶段 | 内容 | 状态 |
|------|------|------|
| 1 | 项目基础搭建 | ✅ 已完成（骨架、配置、health check） |
| 2 | PDF 解析模块 | ✅ 已完成（extractor/structure/formula/chunker + 17 测试） |
| 3 | LLM 分析引擎 | ✅ 已完成（base/deepseek/claude/prompts/analyzer + 24 测试） |
| 4 | Backend API | ✅ 已完成（services/pdf_service + analysis_service、5 端点、40 测试） |
| 5 | 前端界面 | ✅ 已完成（api_client + 4 组件 + app.py、55 测试） |
| 6 | 集成测试与打磨 | ✅ 已完成（README 完善、暗色主题、示例按钮、空文本检测、67 测试） |

**MVP 已完整交付**（Phase 1-6 ✅）：上传 PDF → 解析 → LLM 分析 → 前端展示 → 导出，全链路可用。

**开发进展见 [开发日志.md](开发日志.md)，每次开发必须同步更新该文档。**
**Phase 2-6 已实现：`parse_pdf()` → ParsedDocument、`analyze_paper()` → AnalysisResult、REST API（上传/分析/状态/结果/删除）、Streamlit 前端（配置/上传/进度/结果展示）均可用；marker 为懒加载增强，未安装时用启发式回退。**

## 关键约定

- **API Key 不存储**：用户自带 Key，每次请求从请求体传入（见 `backend/models/request.py`）。
- **marker 懒加载**：marker 依赖 PyTorch（~2GB），PDF 解析模块使用 lazy import，未安装时不应阻塞应用启动。
- **数据目录**：`data/`（uploads/outputs/fixtures）已被 gitignore，只保留 `.gitkeep`。
- **API 契约**（Phase 4 实现）：
  ```
  POST   /api/v1/upload               → { paper_id, filename, pages }
  POST   /api/v1/analyze/{pid}        → { task_id, status }
  GET    /api/v1/analyze/{pid}/status → { status, progress, message }
  GET    /api/v1/analyze/{pid}/result → AnalysisResult
  DELETE /api/v1/analyze/{pid}        → { deleted: true }
  ```

## 核心数据模型

- `ParsedDocument`（`engine/pdf_parser/extractor.py`）：解析出的论文全文、章节、公式、图表、分块。
- `AnalysisResult`（`engine/llm/analyzer.py`）：六类分析输出的统一载体，含 `to_dict()` 序列化。

## 测试

- 测试位于 `tests/`，用 Mock LLM Provider 避免真实 API 调用。
- PDF 解析测试依赖 `data/fixtures/sample_paper.pdf`（Phase 2 时添加，缺失时自动 skip）。
- 前后端通信测试用 FastAPI `TestClient`。
