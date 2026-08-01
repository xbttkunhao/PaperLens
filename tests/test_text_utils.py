"""文本工具测试：parse_json_response 三级容错解析。"""

import pytest

from engine.utils.text_utils import parse_json_response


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
