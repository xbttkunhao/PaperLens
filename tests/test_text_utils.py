"""文本工具测试：parse_json_response 三级容错 + Mermaid 清洗 + 数学包裹。"""

import pytest

from engine.utils.text_utils import (
    ensure_latex_math,
    parse_json_response,
    sanitize_llm_text,
    sanitize_mermaid,
)


# ---------------------------------------------------------------------------
# 一级：标准 JSON
# ---------------------------------------------------------------------------
def test_parse_standard_json():
    """标准 JSON 字符串 → dict。"""
    assert parse_json_response('{"summary": "摘要"}') == {"summary": "摘要"}


def test_parse_with_markdown_fence():
    """带 markdown code fence 的 JSON → dict。"""
    text = '```json\n{"summary": "摘要"}\n```'
    assert parse_json_response(text) == {"summary": "摘要"}


def test_parse_with_surrounding_text():
    """夹杂说明文字的 JSON → dict。"""
    text = '这是结果：\n{"summary": "摘要"}\n以上为结论'
    assert parse_json_response(text) == {"summary": "摘要"}


# ---------------------------------------------------------------------------
# 二级：尾随逗号
# ---------------------------------------------------------------------------
def test_parse_trailing_comma_in_list():
    """数组末尾多余逗号 → 清理后成功解析。"""
    text = '{"contributions": ["a", "b",]}'
    assert parse_json_response(text) == {"contributions": ["a", "b"]}


def test_parse_trailing_comma_in_dict():
    """对象末尾多余逗号 → 清理后成功解析。"""
    text = '{"a": 1, "b": 2,}'
    assert parse_json_response(text) == {"a": 1, "b": 2}


# ---------------------------------------------------------------------------
# 三级：Python 风格布尔 / None
# ---------------------------------------------------------------------------
def test_parse_python_booleans():
    """Python 风格 True/False → JSON 布尔。"""
    text = '{"summary": True, "done": False}'
    assert parse_json_response(text) == {"summary": True, "done": False}


def test_parse_python_none():
    """Python 风格 None → null。"""
    text = '{"title": None}'
    assert parse_json_response(text) == {"title": None}


def test_parse_python_booleans_with_trailing_comma():
    """尾随逗号 + Python 布尔组合 → 成功解析。"""
    text = '{"list": [True, False,],}'
    assert parse_json_response(text) == {"list": [True, False]}


# ---------------------------------------------------------------------------
# 失败路径
# ---------------------------------------------------------------------------
def test_parse_returns_none_for_empty():
    """空 / 空白字符串 → None。"""
    assert parse_json_response("") is None
    assert parse_json_response("   ") is None
    assert parse_json_response(None) is None


def test_parse_returns_none_for_plain_text():
    """无 JSON 的纯文本 → None。"""
    assert parse_json_response("这不是 JSON") is None


def test_parse_returns_none_for_non_dict_json():
    """JSON 但不是 dict（如数组）→ None。"""
    assert parse_json_response("[1, 2, 3]") is None
    assert parse_json_response('"str"') is None


# ---------------------------------------------------------------------------
# sanitize_mermaid
# ---------------------------------------------------------------------------
def test_mermaid_plain_unchanged():
    """无特殊字符的标签不改动。"""
    src = "graph TD; A[输入] --> B[处理] --> C[输出]"
    assert sanitize_mermaid(src) == src


def test_mermaid_label_with_parentheses_quoted():
    """标签含括号 → 加双引号（复现用户报错场景）。"""
    src = "J --> K[引入外层间跳跃too(k) = too0 + too1(co2)]"
    out = sanitize_mermaid(src)
    assert 'K["引入外层间跳跃too(k) = too0 + too1(co2)"]' in out


def test_mermaid_label_with_semicolon_quoted():
    """标签含分号 → 加双引号。"""
    src = "A[计算 x;y] --> B"
    out = sanitize_mermaid(src)
    assert 'A["计算 x;y"]' in out


def test_mermaid_node_shapes_untouched():
    """节点形状语法（[(数据库)] / {决策} / ([圆角])）不改动。"""
    src = "A[(数据库)] --> B{是否完成} --> C([结果])"
    out = sanitize_mermaid(src)
    # 形状语法保持原样
    assert "A[(数据库)]" in out
    assert "B{是否完成}" in out
    assert "C([结果])" in out


def test_mermaid_already_quoted_unchanged():
    """已加引号的标签不改动。"""
    src = 'A["已经引用(ok)"] --> B'
    assert sanitize_mermaid(src) == src


def test_mermaid_empty():
    """空文本返回空。"""
    assert sanitize_mermaid("") == ""
    assert sanitize_mermaid(None) == ""


# ---------------------------------------------------------------------------
# sanitize_llm_text
# ---------------------------------------------------------------------------
def test_sanitize_escapes_tilde():
    """裸 ~（LaTeX 间距泄漏）被转义为 \\~，避免删除线。"""
    src = "能隙大小2Δ0~130 meV，主要出现在小动量区域"
    out = sanitize_llm_text(src)
    assert "2Δ0\\~130 meV" in out, f"~ 应转义：{out}"
    assert "~~" not in out


def test_sanitize_protects_math():
    """$...$ 数学片段不被转义。"""
    src = "临界温度 $T_c$=107 K，能隙 $2\\Delta_0 \\sim 130$ meV"
    out = sanitize_llm_text(src)
    assert "$T_c$" in out, f"数学片段应保留：{out}"
    assert "$2\\Delta_0 \\sim 130$" in out


def test_sanitize_math_and_tilde_combined():
    """数学内有 ~ 保留；数学外的裸 ~ 转义。"""
    src = "公式 $x \\sim y$，然后有~间距，再 $a~b$"
    out = sanitize_llm_text(src)
    assert "$x \\sim y$" in out, "数学内 ~ 应保留"
    assert "有\\~间距" in out, "数学外 ~ 应转义"


def test_sanitize_empty():
    """空文本返回空。"""
    assert sanitize_llm_text("") == ""
    assert sanitize_llm_text(None) == ""


def test_sanitize_display_block_math():
    """$$...$$ 块级数学保留。"""
    src = "公式：$$E = mc^2$$ 结论"
    out = sanitize_llm_text(src)
    assert "$$E = mc^2$$" in out


# ---------------------------------------------------------------------------
# 未转义 LaTeX 反斜杠（JSON 解析失败修复）
# ---------------------------------------------------------------------------
def test_parse_json_response_unescaped_latex_backslash():
    """JSON 字符串内未转义的 LaTeX 反斜杠（\\Delta）应修复后解析成功。

    复现 app.log 报错场景：LLM 输出 "\\Delta"（单反斜杠，非法 JSON 转义），
    json.loads 抛 "Invalid \\escape"。
    """
    text = '{"results": "the gap \\Delta_0 is 130 meV", "setup": "T_c = 107 K"}'
    parsed = parse_json_response(text)
    assert parsed is not None
    assert "\\Delta_0" in parsed["results"], f"应保留 \\Delta 字面量：{parsed}"
    assert parsed["setup"] == "T_c = 107 K"


def test_parse_json_response_single_quoted_dict():
    """Python 风格单引号 dict（ast.literal_eval 兜底）。"""
    text = "{'setup': 'measured gap', 'results': 'T_c = 107 K'}"
    parsed = parse_json_response(text)
    assert parsed is not None
    assert parsed["setup"] == "measured gap"
    assert parsed["results"] == "T_c = 107 K"


# ---------------------------------------------------------------------------
# ensure_latex_math：裸数学片段自动包裹 $...$
# ---------------------------------------------------------------------------
def test_ensure_math_wraps_greek_token():
    """含希腊字母的连续片段应被 $...$ 包裹（实验段落的裸公式）。"""
    out = ensure_latex_math("能隙 2Δ0~130 meV，临界温度 Tc=107 K")
    assert "$2Δ0~130$" in out, f"Δ 片段应被包裹：{out}"
    # Tc=107 K 无数学信号（无希腊字母/LaTeX 命令），保持原样
    assert "Tc=107 K" in out


def test_ensure_math_wraps_latex_command():
    """含 LaTeX 命令（\\Delta）的片段应被包裹。"""
    out = ensure_latex_math("gap \\Delta_0 = 130 meV")
    assert "$\\Delta_0$" in out, f"LaTeX 命令应被包裹：{out}"


def test_ensure_math_keeps_existing_math():
    """已用 $...$ 包裹的数学不应被二次包裹。"""
    src = "临界温度 $T_c$=107 K，能隙 2Δ0"
    out = ensure_latex_math(src)
    assert out.count("$T_c$") == 1, f"已有数学不应重复包裹：{out}"
    assert "$2Δ0$" in out, "裸片段仍应被包裹"


def test_ensure_math_plain_text_unchanged():
    """无数学信号的普通文本应原样保留。"""
    src = "实验结果表明方法有效，对比 baseline 提升明显。"
    assert ensure_latex_math(src) == src


def test_ensure_math_empty():
    """空文本返回空。"""
    assert ensure_latex_math("") == ""
    assert ensure_latex_math(None) == ""
