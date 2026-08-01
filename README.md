# PaperLens 📄

**AI 论文阅读助手**：上传论文 PDF，自动生成结构化笔记——摘要、核心贡献、方法流程图、公式解释、实验结果、审稿问题，并附原文引用对照（点击展开原文 + 页码）。

参考 NotebookLM / SciSpace / Explainpaper，做一个小而精的本地版本：你的论文和 API Key 只在你自己的电脑上处理。

## ✨ 功能

- 📝 论文摘要 · ⭐ 核心贡献 · 🧭 方法流程图 · ∑ 公式解释 · 📊 实验结果 · ❓ 审稿问题
- 📖 **原文引用对照**：关键论断附原文出处，可展开核对（含页码/段落）
- 🎨 **5 款界面主题**（极简 / 深空 / 纸墨 / 终端 / 杂志）
- 🔀 **8 家 LLM Provider** 自由切换
- 📥 导出 Markdown / JSON

## 🚀 快速开始

需要 **Python 3.11+**。

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 可选：生成示例论文（测试 / "加载示例"按钮使用）
python tests/make_fixture.py

# 3. 一键启动（FastAPI 后端 + Streamlit 前端）
python run.py
```

打开 http://localhost:8501：

1. 侧边栏选择 **Provider**，填入对应 **API Key**
2. 选择**模型**（预设列表，或选"✨ 自定义..."手动输入模型 ID）
3. 上传 PDF（**可多选**），点击"开始分析"
4. 概览视图实时看进度（最多 3 篇并行），完成后在 5 个 Tab 查看结果并导出

## 🔑 支持的 LLM

| Provider | 默认模型 | 说明 |
|----------|---------|------|
| DeepSeek | `deepseek-v4-flash` | 国产推理模型 |
| OpenAI | `gpt-5.4-mini` | GPT 系列 |
| Claude | `claude-sonnet-5` | Anthropic 系列 |
| Kimi（月之暗面） | `kimi-k2.6` | 超长上下文 |
| 智谱 GLM | `GLM-4.7-Flash` | 含免费 Flash 模型 |
| 通义千问 | `qwen3.6-plus` | 阿里百炼 |
| Groq | `llama-3.1-8b-instant` | 极速推理开源模型 |
| Ollama | `llama3.1:8b` | 本地运行，免 API Key |

> API Key 保存在本地 `data/user_config.json`（已 gitignore，不入库）——明文存储，请勿分享该文件；换环境使用删除即可。

## 🛠️ 开发

```bash
pip install -e ".[dev]"   # 安装开发依赖（pytest 等）
pytest                    # 103 个测试（mock LLM，不消耗 API）
```

架构：`Frontend (Streamlit) → Backend (FastAPI) → Engine (纯 Python)`。Engine 层无 Web 依赖，可独立测试与复用。

**快速扩展**：
- **新增 LLM Provider**：`engine/llm/provider_config.py` 加一条配置即可（OpenAI 兼容服务一行搞定）
- **新增分析类型**：`engine/llm/prompts.py` 加模板 → `analyzer.py` 注册 → `backend/models/request.py` 加开关 → `sidebar.py` 加选项
- 单独启动：`uvicorn backend.main:app --port 8000` + `streamlit run frontend/app.py --server.port 8501`

## ❓ 常见问题

| 问题 | 排查 |
|------|------|
| 分析报 401 / failed | API Key 无效，检查侧边栏或 `.env` |
| 结果中某类为空 | 该任务被容错跳过，看「原始数据」Tab 的 `raw_responses` |
| 上传后"无可提取文本" | 扫描件 PDF（无文本层），需 OCR 版本 |
| 模型列表过时 | 选"✨ 自定义..."手动输入模型 ID |

## 🔒 隐私

- 完全本地运行：论文、分析结果、API Key 只保存在本机 `data/`
- `data/`、`logs/` 已被 Git 忽略：clone 仓库不包含任何用户数据

## 📄 许可证

[MIT](LICENSE)
