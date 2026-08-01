"""本地用户配置持久化（主题 / Provider / 模型 / API Key）。

保存用户上次输入的内容，下次打开自动加载。配置文件位于
`data/user_config.json`（已 gitignore，不会入库）。

注意：API Key 为本地明文保存，请勿共享该文件；如需换环境使用，删除该文件即可。
"""

import json
from pathlib import Path

# 配置文件路径：项目根目录下的 data/（运行时数据目录）
CONFIG_FILE = Path(__file__).resolve().parents[2] / "data" / "user_config.json"

# 需要持久化的 session_state 键
PERSISTED_KEYS = [
    "theme",
    "provider",
    "model",
    "api_keys",
    "analysis_options",
]

# 上次保存/加载的配置子集（模块级缓存，用于变化检测，避免每次 rerun 都写盘）
_last_saved: dict = {}


def _subset(cfg: dict) -> dict:
    """只取持久化键对应的值。"""
    return {k: cfg.get(k) for k in PERSISTED_KEYS}


def load_config() -> dict:
    """从本地 JSON 加载保存的配置；文件缺失或损坏返回空 dict。

    同时把加载结果记入模块级缓存，使首次 persist 不做无意义写盘。
    """
    global _last_saved
    try:
        if not CONFIG_FILE.exists():
            return {}
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {}
        _last_saved = _subset(data)
        return data
    except (OSError, json.JSONDecodeError):
        return {}


def save_config(config: dict) -> bool:
    """将配置写入本地 JSON 文件（原子写：先写临时文件再替换）。

    返回是否写入成功；文件系统错误时不抛异常，静默返回 False。
    """
    try:
        CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = CONFIG_FILE.with_suffix(".json.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        tmp.replace(CONFIG_FILE)
        return True
    except OSError:
        return False


def persist_from_session(session_state) -> bool:
    """从 session_state 提取持久化键并保存；与上次保存值一致时不写盘。

    session_state 需支持 .get()（streamlit 的 SessionState 即满足）。
    """
    global _last_saved
    current = _subset(session_state)
    if current == _last_saved:
        return False
    if save_config(current):
        _last_saved = current
        return True
    return False
