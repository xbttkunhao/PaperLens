"""通用文本处理工具。"""

from __future__ import annotations

import json
import re


def normalize_whitespace(text: str) -> str:
    """将连续空白字符规范化为单个空格。"""
    return re.sub(r"\s+", " ", text).strip()


def extract_json_from_response(text: str) -> str:
    """从 LLM 响应中提取 JSON 内容。

    处理 LLM 常见问题：添加 markdown code fence、额外说明文字等。
    TODO(Phase 3): 完善正则 fallback 解析。
    """
    # 去掉 markdown code fence
    text = re.sub(r"```(?:json)?", "", text)
    # 找到第一个 { 到最后一个 } 之间的内容
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]
    return text


def parse_json_response(text: str) -> dict | None:
    """从 LLM 响应解析 JSON dict。

    流程：
    1. 用 extract_json_from_response 提取 JSON 子串
    2. json.loads 解析
    3. 成功返回 dict，失败（不是 dict 或解析错误）返回 None

    容错处理（LLM 常见输出问题）：
    - 额外说明文字、markdown code fence：由 extract_json_from_response 处理
    - JSON 尾随逗号（数组/对象末尾多余逗号）：清理后重试
    - Python 风格布尔/None（True/False/None）：转为 JSON 小写形式后重试

    Args:
        text: LLM 返回的原始文本。

    Returns:
        解析出的 dict；无法解析或结果不是 dict 时返回 None。
    """
    if not isinstance(text, str) or not text.strip():
        return None

    json_str = extract_json_from_response(text).strip()
    if not json_str:
        return None

    def _to_dict_or_none(parsed: object) -> dict | None:
        """仅当解析结果为 dict 时返回，否则返回 None。"""
        return parsed if isinstance(parsed, dict) else None

    # 1. 标准解析（覆盖绝大多数正常响应）
    try:
        return _to_dict_or_none(json.loads(json_str))
    except json.JSONDecodeError:
        pass

    # 2. 清理尾随逗号后重试（LLM 常在数组/对象末尾多打一个逗号）
    #    例如 "{'a': [1, 2,],}" -> "{'a': [1, 2]}"
    try:
        cleaned = re.sub(r",(\s*[}\]])", r"\1", json_str)
        return _to_dict_or_none(json.loads(cleaned))
    except json.JSONDecodeError:
        pass

    # 3. 转换 Python 风格布尔/None 后重试（True->true / False->false / None->null）
    #    仅作为最后兜底，可能误替换字符串字面量，但换取更高的解析成功率。
    try:
        converted = (
            json_str.replace("True", "true").replace("False", "false").replace("None", "null")
        )
        return _to_dict_or_none(json.loads(converted))
    except json.JSONDecodeError:
        return None


def truncate_text(text: str, max_chars: int = 12000) -> str:
    """截断文本到最大字符数，保留尾部避免截断语义。"""
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n...[截断]..."
