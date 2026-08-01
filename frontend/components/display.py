"""结果展示组件：Tab 式展示分析结果 + 导出 Markdown + 重新上传。"""

import json

import streamlit as st

from engine.utils.text_utils import ensure_latex_math, sanitize_llm_text, sanitize_mermaid
from frontend.utils import session


def _md(text: str) -> str:
    """清洗 LLM 叙述文本后经 markdown 渲染。

    处理链：裸数学片段自动包裹 $...$（ensure_latex_math）→ 保护 $...$、
    转义裸 ~ 防删除线（sanitize_llm_text）。
    """
    return sanitize_llm_text(ensure_latex_math(text))


def _render_evidence(evidence: list, label: str) -> None:
    """渲染原文引用：expander 展开原文句子 + 页码标注（对照原文验证用）。

    evidence 结构：[{"claim": "论断", "quote": "原文句子", "section": "章节", "page": 页码}]
    """
    if not evidence:
        return
    with st.expander(f"📖 {label}（{len(evidence)} 条）"):
        for ref in evidence:
            claim = ref.get("claim", "")
            if claim:
                st.markdown(f"**{_md(claim)}**")
            quote = ref.get("quote", "")
            if quote:
                st.markdown(f"> {_md(quote)}")
            page = ref.get("page") or 0
            loc = f"第 {page} 页" if page else "未定位"
            section = ref.get("section", "")
            hint = f"{section} · " if section else ""
            st.caption(f"原文位置：{hint}{loc}")
            st.divider()


def _build_markdown(result: dict, filename: str = "论文分析笔记") -> str:
    """将分析结果组装为 Markdown 文本（供导出下载）。"""
    lines: list[str] = []
    lines.append(f"# {filename}\n")

    if result.get("summary"):
        lines.append("## 摘要\n")
        lines.append(_md(result["summary"]) + "\n")

    if result.get("core_contributions"):
        lines.append("## 核心贡献\n")
        for c in result["core_contributions"]:
            lines.append(f"- {_md(c)}")
        lines.append("")

    if result.get("method_flowchart"):
        lines.append("## 方法流程图\n")
        lines.append("```mermaid")
        lines.append(sanitize_mermaid(result["method_flowchart"]))
        lines.append("```\n")

    if result.get("formula_explanations"):
        lines.append("## 关键公式解释\n")
        for f in result["formula_explanations"]:
            latex = f.get("latex", "")
            explanation = f.get("explanation", "")
            lines.append(f"### 公式：`{latex}`")
            lines.append(f"{_md(explanation)}")
            variables = f.get("variables") or {}
            if variables:
                lines.append("变量说明：")
                for var, meaning in variables.items():
                    lines.append(f"- `{var}`：{meaning}")
            lines.append("")

    exp = result.get("experimental_results") or {}
    if exp.get("setup") or exp.get("results") or exp.get("conclusion"):
        lines.append("## 实验结果\n")
        if exp.get("setup"):
            lines.append(f"**实验设置**：{_md(exp['setup'])}\n")
        if exp.get("results"):
            lines.append(f"**主要结果**：{_md(exp['results'])}\n")
        if exp.get("conclusion"):
            lines.append(f"**结论**：{_md(exp['conclusion'])}\n")

    if result.get("reviewer_questions"):
        lines.append("## 审稿问题\n")
        for i, q in enumerate(result["reviewer_questions"], 1):
            lines.append(f"{i}. {_md(q)}")
        lines.append("")

    return "\n".join(lines)


def render(result: dict, paper: dict | None = None) -> None:
    """渲染分析结果（Tab 式）。

    Args:
        result: AnalysisResult dict。
        paper: 当前论文条目（含 filename 等元数据，来自 session.papers）。
    """
    if not result:
        st.warning("暂无分析结果")
        return

    # 顶部：返回列表 + 元数据 + 导出
    if paper is not None:
        if st.button("← 返回论文列表"):
            st.session_state["active_paper_id"] = None
            st.rerun()
    st.title("📊 分析结果")
    paper_id = result.get("paper_id", "")
    filename = (paper or {}).get("filename", "") or st.session_state.get("filename", "")
    if paper_id:
        st.caption(f"论文：{filename or paper_id} ｜ Paper ID：{paper_id}")

    md_text = _build_markdown(result, filename or "论文分析笔记")
    st.download_button(
        "📥 导出 Markdown",
        data=md_text.encode("utf-8"),
        file_name=f"{filename or 'paper'}_note.md".replace(".pdf", ""),
        mime="text/markdown",
    )

    tabs = st.tabs(["📋 概览", "🧪 方法论", "📊 实验", "❓ 审稿", "📦 原始数据"])

    # Tab 1: 概览
    with tabs[0]:
        if result.get("summary"):
            st.markdown("### 摘要")
            st.markdown(_md(result["summary"]))
            _render_evidence(result.get("summary_evidence") or [], "摘要原文出处")
        else:
            st.caption("未生成摘要")
        if result.get("core_contributions"):
            st.markdown("### 核心贡献")
            for c in result["core_contributions"]:
                st.markdown(f"- {_md(c)}")
            _render_evidence(result.get("contributions_evidence") or [], "核心贡献原文出处")

    # Tab 2: 方法论
    with tabs[1]:
        if result.get("method_flowchart"):
            st.markdown("### 方法流程图")
            flowchart = sanitize_mermaid(result["method_flowchart"])
            st.markdown(f"```mermaid\n{flowchart}\n```")
        else:
            st.caption("未生成流程图")
        if result.get("formula_explanations"):
            st.markdown("### 关键公式解释")
            for i, f in enumerate(result["formula_explanations"], 1):
                latex_str = f.get("latex", "")
                with st.expander(f"公式 {i}"):
                    if latex_str:
                        st.latex(latex_str)  # 用 KaTeX 渲染公式
                    explanation = f.get("explanation", "")
                    if explanation:
                        st.markdown(_md(explanation))  # 支持内联 $...$ LaTeX
                    variables = f.get("variables") or {}
                    if variables:
                        st.markdown("**变量说明**")
                        for var, meaning in variables.items():
                            st.markdown(f"- `{var}`：{meaning}")
        else:
            st.caption("未检测到公式（或论文无 LaTeX 文本层）")

    # Tab 3: 实验
    with tabs[2]:
        exp = result.get("experimental_results", {})
        if exp.get("setup"):
            st.markdown("### 实验设置")
            st.markdown(_md(exp["setup"]))
        if exp.get("results"):
            st.markdown("### 实验结果")
            st.markdown(_md(exp["results"]))
        if exp.get("conclusion"):
            st.markdown("### 结论")
            st.markdown(_md(exp["conclusion"]))
        if not any(exp.get(k) for k in ("setup", "results", "conclusion")):
            st.info(
                "实验总结未生成。可能原因：LLM 返回了空内容，或论文的实验呈现方式与提示词不匹配。"
                "可查看「原始数据」Tab 中的 raw_responses 排查。"
            )

    # Tab 4: 审稿
    with tabs[3]:
        if result.get("reviewer_questions"):
            st.markdown("### Reviewer 问题")
            questions_text = "\n".join(
                f"{i}. {q}" for i, q in enumerate(result["reviewer_questions"], 1)
            )
            st.code(questions_text, language=None)
            st.download_button(
                "📋 复制审稿问题",
                data=questions_text.encode("utf-8"),
                file_name="reviewer_questions.txt",
                mime="text/plain",
            )
        else:
            st.caption("未生成审稿问题")

    # Tab 5: 原始数据
    with tabs[4]:
        st.json(result)
        st.download_button(
            "📥 导出 JSON",
            data=json.dumps(result, ensure_ascii=False, indent=2).encode("utf-8"),
            file_name=f"{filename or 'paper'}_raw.json".replace(".pdf", ""),
            mime="application/json",
        )

    st.divider()
    if st.button("🔄 上传新论文", use_container_width=True):
        session.reset_analysis()
        st.rerun()
