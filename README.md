# AI Paper Reading Assistant 📄

AI 论文阅读助手：上传论文 PDF → 自动生成结构化笔记 → 提取关键公式 → 生成 related work → 帮助写 review。

参考 **NotebookLM / SciSpace / Explainpaper**，做一个小而精的版本。

## ✨ 功能特性

上传论文 PDF 后自动输出：

- 📝 **论文摘要** — 200-300 字精炼总结
- ⭐ **核心贡献** — 3-5 条核心贡献要点
- 🧭 **方法流程图** — Mermaid 流程图
- ∑ **关键公式解释** — 公式的通俗解释与变量定义
- 📊 **实验结果总结** — 实验设置、指标、结论
- ❓ **Reviewer 问题** — 5-8 个批判性审稿问题

## 🏗️ 技术栈

| 层 | 技术 |
|----|------|
| 后端 | Python + FastAPI |
| PDF 解析 | pymupdf + marker |
| LLM | DeepSeek API / Claude API |
| 前端 | Streamlit |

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

# 4. 配置环境变量
cp .env.example .env
# 编辑 .env，填入你的 API Key

# 5. 启动（可选：安装 PDF 解析依赖）
# pip install marker-pdf   # 依赖 PyTorch，约 2GB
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

1. 在侧边栏输入你的 API Key（DeepSeek 或 Claude）
2. 上传论文 PDF
3. 点击"开始分析"
4. 查看结构化笔记

## 🧪 测试

```bash
pytest
```

## 📁 项目结构

```
├── backend/          # FastAPI 后端
│   ├── api/          # REST API 端点
│   ├── core/         # 配置与异常
│   └── models/       # 请求/响应模型
├── engine/           # 核心引擎（纯 Python）
│   ├── pdf_parser/   # PDF 解析
│   └── llm/          # LLM 分析引擎
├── frontend/         # Streamlit 前端
│   ├── components/   # UI 组件
│   └── utils/        # API 客户端与状态管理
├── tests/            # 测试套件
├── data/             # 运行时数据（gitignored）
├── run.py            # 一键启动脚本
├── requirements.txt
└── pyproject.toml
```

## 📋 开发规划

阶段式开发规划见 [项目开发规划.md](项目开发规划.md)。

| 阶段 | 内容 | 预计时间 | 状态 |
|------|------|---------|------|
| 1 | 项目基础搭建 | 第 1-2 天 | ✅ |
| 2 | PDF 解析模块 | 第 3-7 天 | ✅ |
| 3 | LLM 分析引擎 | 第 8-14 天 | ✅ |
| 4 | Backend API | 第 15-17 天 | ✅ |
| 5 | 前端界面 | 第 18-22 天 | ✅ |
| 6 | 集成测试 | 第 23-28 天 | ⏳ |

## 🔒 隐私

- 本项目本地运行，API Key 由用户自带，不存储
- 论文文件仅保存在本地 `data/` 目录

## 📄 许可证

MIT
