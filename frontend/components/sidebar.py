"""侧边栏组件：API Key 配置、Provider/模型选择、分析选项、主题切换、连接测试。"""

import streamlit as st

from engine.llm.provider_config import DEFAULT_PROVIDER, PROVIDERS
from frontend import styles
from frontend.utils import config_store
from frontend.utils.api_client import get_client

# 自定义模型选项（模型下拉栏末尾，选中后弹出手动输入）
CUSTOM_MODEL_LABEL = "✨ 自定义..."

# 六类分析任务的选项键名与中文标签（与 backend AnalysisOptions 字段对应）
ANALYSIS_OPTIONS = [
    ("summary", "论文摘要"),
    ("contributions", "核心贡献"),
    ("method", "方法流程图"),
    ("formulas", "公式解释"),
    ("experiments", "实验结果"),
    ("reviewer", "审稿问题"),
]


def render() -> None:
    """渲染侧边栏配置面板。"""
    with st.sidebar:
        st.header("⚙️ 配置")

        # 紧凑主题下拉栏
        current_theme = st.session_state.get("theme", styles.DEFAULT_THEME)
        key_to_label = {key: label for key, label in styles.THEME_OPTIONS}
        label_to_key = {label: key for key, label in styles.THEME_OPTIONS}
        labels = list(label_to_key.keys())
        current_label = key_to_label.get(current_theme, key_to_label[styles.DEFAULT_THEME])
        chosen = st.selectbox(
            "🎨 主题",
            labels,
            index=labels.index(current_label),
            help="切换界面风格",
        )
        selected_key = label_to_key[chosen]
        if selected_key != current_theme:
            st.session_state["theme"] = selected_key
            st.rerun()

        st.divider()
        st.subheader("LLM 配置")

        # ---- Provider 下拉（注册表驱动） ----
        provider_key = st.session_state.get("provider", DEFAULT_PROVIDER)
        if provider_key not in PROVIDERS:  # 配置持久化损坏兜底
            provider_key = DEFAULT_PROVIDER
        labels = [p.label for p in PROVIDERS.values()]
        label_to_key = {p.label: p.name for p in PROVIDERS.values()}
        current_label = PROVIDERS[provider_key].label
        chosen_label = st.selectbox(
            "Provider",
            labels,
            index=labels.index(current_label),
            help="选择用于分析的 LLM 提供商",
        )
        selected_key = label_to_key[chosen_label]
        if selected_key != provider_key:
            st.session_state["provider"] = selected_key
            # 模型不跨 Provider 通用：切换时重置为新 Provider 的默认模型
            st.session_state["model"] = PROVIDERS[selected_key].default_model
            st.rerun()
        cfg = PROVIDERS[selected_key]

        # ---- API Key：当前 Provider 外层可见，其余折叠 ----
        api_keys = dict(st.session_state.get("api_keys", {}))
        if cfg.require_api_key:
            current_key = st.text_input(
                f"{cfg.label} API Key",
                type="password",
                value=api_keys.get(selected_key, ""),
                help=f"获取 Key：{cfg.api_key_help}",
            )
            api_keys[selected_key] = current_key

            # 其他 Provider 的 Key 折叠展开，节省侧边栏空间
            others = {k: p for k, p in PROVIDERS.items() if k != selected_key and p.require_api_key}
            with st.expander("🔑 其他 Provider 的 Key"):
                for key, p in others.items():
                    v = st.text_input(
                        f"{p.label} API Key",
                        type="password",
                        value=api_keys.get(key, ""),
                        help=f"获取 Key：{p.api_key_help}",
                    )
                    api_keys[key] = v
        else:
            st.caption(f"✅ {cfg.label} 为本地服务，无需 API Key（先运行 `ollama serve`）")
        st.session_state["api_keys"] = api_keys

        # ---- 模型下拉（Provider 预设列表 + 自定义） ----
        model_options = list(cfg.models)
        saved_model = st.session_state.get("model", "") or ""
        if saved_model and saved_model not in model_options:
            model_options.insert(0, saved_model)  # 历史自定义模型置顶
        model_options.append(CUSTOM_MODEL_LABEL)
        current_index = model_options.index(saved_model) if saved_model in model_options else 0
        chosen_model = st.selectbox(
            "模型",
            model_options,
            index=current_index,
            help=f"默认：{cfg.default_model}；选项更新不及时可手动输入",
        )
        if chosen_model == CUSTOM_MODEL_LABEL:
            custom = st.text_input(
                "自定义模型名",
                value="" if saved_model in cfg.models else saved_model,
                placeholder="输入模型 ID（如 deepseek-v4-pro）",
            )
            st.session_state["model"] = custom.strip()
        else:
            st.session_state["model"] = chosen_model

        st.subheader("分析选项")
        current = st.session_state.get("analysis_options", {})
        st.caption("选择要生成的分析类型")
        updated = dict(current)
        for key, label in ANALYSIS_OPTIONS:
            updated[key] = st.checkbox(label, value=bool(current.get(key, True)))
        st.session_state["analysis_options"] = updated

        st.divider()

        if st.button("🔌 测试连接", use_container_width=True):
            client = get_client()
            if client.health_check():
                st.success("✅ 后端连接正常")
            else:
                st.error("❌ 无法连接后端，请确认已启动（python run.py）")

        # 配置持久化：主题/Provider/模型/API Key 变化时写入本地 JSON，下次打开自动加载
        config_store.persist_from_session(st.session_state)
