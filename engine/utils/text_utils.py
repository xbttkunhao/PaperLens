"""通用文本处理工具。"""

from __future__ import annotations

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


def truncate_text(text: str, max_chars: int = 12000) -> str:
    """截断文本到最大字符数，保留尾部避免截断语义。"""
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n...[截断]..."
