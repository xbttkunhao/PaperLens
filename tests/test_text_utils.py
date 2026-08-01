"""文本工具测试：parse_json_response 三级容错 + Mermaid 清洗。"""

import pytest

from engine.utils.text_utils import parse_json_response, sanitize_mermaid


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
