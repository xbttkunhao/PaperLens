"""前端应用冒烟测试（streamlit.testing.AppTest）。

AppTest 在内存中执行 app.py 脚本，模拟浏览器交互。通过 mock
各组件模块中的 get_client() 引用，避免真实后端 / LLM 调用。
"""

from unittest.mock import MagicMock, patch

import pytest

from streamlit.testing.v1 import AppTest

from frontend.utils import config_store

pytest.importorskip("streamlit", minversion="1.30")


@pytest.fixture(autouse=True)
def _isolate_config_file(tmp_path):
    """隔离用户配置文件：测试使用临时路径，避免污染/受真实 data/user_config.json 影响。"""
    with patch.object(config_store, "CONFIG_FILE", tmp_path / "user_config.json"):
        yield

# 模拟后端返回的完整分析结果
MOCK_RESULT = {
    "paper_id": "p123",
    "summary": "这是一个由 Mock 后端生成的测试摘要。",
    "summary_evidence": [
        {"claim": "提出新的注意力机制", "quote": "We propose a novel attention mechanism.", "section": "Introduction", "page": 2},
    ],
    "core_contributions": ["提出了一种新的注意力机制"],
    "contributions_evidence": [
        {"claim": "提出了一种新的注意力机制", "quote": "This work introduces attention.", "section": "Method", "page": 3},
    ],
    "method_flowchart": "graph TD; A[输入] --> B[处理] --> C[输出]",
    "formula_explanations": [
        {"latex": "y = Wx + b", "explanation": "线性变换。", "variables": {"W": "权重矩阵"}}
    ],
    "experimental_results": {"setup": "WMT14", "results": "提升 2 个点", "conclusion": "方法有效"},
    "reviewer_questions": ["基线选择是否公平？"],
    "raw_responses": {"summary": '{"summary": "mock"}'},
}


def _make_mock_client() -> MagicMock:
    """构造模拟 APIClient：覆盖上传/触发/状态/结果全流程。"""
    client = MagicMock()
    client.health_check.return_value = True
    client.upload_pdf.return_value = {"paper_id": "p123", "filename": "a.pdf", "pages": 3}
    client.start_analysis.return_value = {
        "task_id": "p123", "paper_id": "p123", "status": "analyzing",
    }
    client.get_analysis_status.return_value = {
        "paper_id": "p123", "status": "complete", "progress": 1.0, "message": "分析完成",
    }
    client.get_analysis_result.return_value = MOCK_RESULT
    return client


@pytest.fixture
def mock_client():
    """将各组件模块中的 get_client() 引用替换为返回模拟客户端的工厂。

    注意：组件通过 `from ... import get_client` 引入，引用绑定在组件模块命名空间，
    需逐一 patch，而非 patch api_client 模块本身。
    """
    client = _make_mock_client()
    with (
        patch("frontend.components.sidebar.get_client", return_value=client),
        patch("frontend.components.uploader.get_client", return_value=client),
        patch("frontend.components.progress.get_client", return_value=client),
    ):
        yield client


def _run_app() -> AppTest:
    """运行 app.py 并返回 AppTest 实例。"""
    at = AppTest.from_file("frontend/app.py", default_timeout=30)
    at.run()
    return at


def _click_button_by_label(at: AppTest, label: str) -> None:
    """按 label 查找并点击按钮（AppTest 按钮顺序与 DOM 不同，不能用下标）。"""
    matches = [b for b in at.button if b.label == label]
    assert matches, f"未找到按钮：{label}，现有 {[b.label for b in at.button]}"
    matches[0].click().run()


def test_app_initial_load():
    """初始加载：上传视图，无异常。"""
    at = _run_app()
    assert len(at.exception) == 0, f"应用启动异常：{at.exception}"
    assert at.session_state["papers"] == []
    assert len(at.file_uploader) == 1
    assert len(at.checkbox) == 6, "侧边栏应有 6 个分析选项"
    assert len(at.selectbox) >= 1, "侧边栏应有主题下拉栏"
    # 主题 hero（HTML 标题）已注入
    assert any("论文阅读助手" in m.value for m in at.markdown)


def test_full_upload_analyze_display_flow(mock_client):
    """完整流程：上传 → 开始分析 → 概览轮询 → 查看结果 → 结果视图。"""
    at = _run_app()

    # 1. 上传文件（AppTest upload(value, content)：value=文件名, content=字节）
    at.file_uploader[0].upload("a.pdf", b"%PDF-1.4 fake pdf content").run()
    assert mock_client.upload_pdf.call_count == 0, "上传后不应立即调用后端上传"

    # 2. 点击"开始分析"
    _click_button_by_label(at, "🚀 开始分析")

    # 3. 概览视图：papers 已填充，mock 状态立即 complete
    assert len(at.exception) == 0, f"流程异常：{at.exception}"
    papers = at.session_state["papers"]
    assert len(papers) == 1, f"应有 1 篇论文，实际 {len(papers)}"
    assert papers[0]["status"] == "complete", f"mock 应立即完成，实际 {papers[0]['status']}"
    assert mock_client.upload_pdf.call_count == 1
    assert mock_client.start_analysis.call_count == 1

    # 4. 点击"查看结果" → 结果视图
    _click_button_by_label(at, "📊 查看结果")
    assert at.session_state["active_paper_id"] == "p123"
    assert mock_client.get_analysis_result.call_count == 1

    # 结果视图应展示摘要
    texts = [t.value for t in at.markdown]
    assert any("摘要" in t for t in texts), "结果视图应展示摘要"
    # 原文引用 expander 应渲染
    expander_labels = [e.label for e in at.expander]
    assert any("原文出处" in l for l in expander_labels), (
        f"结果视图应渲染原文出处 expander，实际 {expander_labels}"
    )


def test_sidebar_test_connection(mock_client):
    """点击侧边栏"测试连接"→ 后端可达提示。"""
    at = _run_app()
    _click_button_by_label(at, "🔌 测试连接")
    assert len(at.exception) == 0
    texts = [s.value for s in at.success]
    assert any("后端连接正常" in t for t in texts)
    assert mock_client.health_check.call_count == 1


def test_saved_config_loaded_into_session():
    """本地保存过的配置应作为 session_state 默认值加载（theme/provider/模型/Key）。"""
    config_store.save_config({
        "theme": "light",
        "provider": "claude",
        "model": "claude-sonnet-5",
        "api_keys": {"claude": "sk-ant-test"},
        "analysis_options": {"summary": False},
    })
    at = _run_app()
    assert len(at.exception) == 0, f"应用启动异常：{at.exception}"
    assert at.session_state["theme"] == "light"
    assert at.session_state["provider"] == "claude"
    assert at.session_state["model"] == "claude-sonnet-5"
    assert at.session_state["api_keys"].get("claude") == "sk-ant-test"
    # 分析选项合并：保存的 summary=False 生效，其余保持默认
    assert at.session_state["analysis_options"]["summary"] is False
    assert at.session_state["analysis_options"]["contributions"] is True


def test_legacy_config_migrated():
    """旧版配置格式（deepseek_key/claude_key/model_override）应迁移到新格式。"""
    config_store.save_config({
        "theme": "dark",
        "provider": "deepseek",
        "model_override": "deepseek-reasoner",
        "deepseek_key": "sk-legacy",
        "claude_key": "",
    })
    at = _run_app()
    assert len(at.exception) == 0, f"应用启动异常：{at.exception}"
    assert at.session_state["api_keys"].get("deepseek") == "sk-legacy"
    assert at.session_state["model"] == "deepseek-reasoner"


def test_provider_and_model_dropdowns():
    """侧边栏应有 Provider 与模型下拉；切换 Provider 更新 session_state。"""
    at = _run_app()
    assert at.session_state["provider"] == "deepseek", "默认应为 deepseek"

    # selectbox 顺序：主题(0)、Provider(1)、模型(2)
    assert len(at.selectbox) >= 3, "应有主题/Provider/模型三个下拉"
    # 默认模型 = deepseek 的默认模型
    assert at.session_state["model"] == "deepseek-v4-flash"

    # 切换到 Claude → rerun 后 provider 更新、模型变为 claude 默认
    at.selectbox[1].set_value("Claude").run()
    assert len(at.exception) == 0, f"切换 Provider 异常：{at.exception}"
    assert at.session_state["provider"] == "claude"
    assert at.session_state["model"] == "claude-sonnet-5"


def test_model_custom_option():
    """模型下拉选择"自定义..."后应出现手动输入框并保存 model。"""
    at = _run_app()
    # 模型下拉是第 3 个（索引 2），选择自定义
    at.selectbox[2].set_value("✨ 自定义...").run()
    assert len(at.exception) == 0, f"自定义选项异常：{at.exception}"
    # 出现自定义模型输入框（text_input）
    assert len(at.text_input) >= 1, "自定义模型名输入框应出现"
    at.text_input[-1].set_value("my-custom-model").run()
    assert len(at.exception) == 0
    assert at.session_state["model"] == "my-custom-model"


def test_theme_switch():
    """侧边栏主题下拉切换：选择新主题 → session_state["theme"] 更新。"""
    at = _run_app()
    assert at.session_state["theme"] == "dark", "默认应为 dark 主题"

    assert len(at.selectbox) >= 1, "侧边栏应有主题下拉栏"
    # 切换到"纯净白"
    at.selectbox[0].set_value("☀️ 极简净白").run()
    assert len(at.exception) == 0
    assert at.session_state["theme"] == "light"

    # 再切换到"终端复古"
    at.selectbox[0].set_value("💻 终端复古").run()
    assert at.session_state["theme"] == "terminal"
