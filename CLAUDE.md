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
  - `llm/` — LLM 分析编排。公开 API：`analyze_paper() -> AnalysisResult`
- **`backend/`** — FastAPI 薄路由层，验证输入、委托 engine、返回结构化 JSON。前缀 `/api/v1`。
- **`frontend/`** — Streamlit 应用，通过 `frontend/utils/api_client.py` 与后端通信。

**设计原则**：未来升级为 Web 付费服务时，engine 和 backend API 可直接复用，只需替换 frontend。

## 阶段开发状态

项目按 [项目开发规划.md](项目开发规划.md) 分 6 阶段开发（当前目标 1 个月 MVP）：

| 阶段 | 内容 | 状态 |
|------|------|------|
| 1 | 项目基础搭建 | ✅ 已完成（骨架、配置、health check） |
| 2 | PDF 解析模块 | ⏳ 未开始 |
| 3 | LLM 分析引擎 | ⏳ 未开始 |
| 4 | Backend API | ⏳ 未开始 |
| 5 | 前端界面 | ⏳ 未开始 |
| 6 | 集成测试 | ⏳ 未开始 |

**当前所有函数均为占位（`raise NotImplementedError("Phase N 实现")`），实现时按注释中的 TODO 补齐。**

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
