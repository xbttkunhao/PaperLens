"""用户配置持久化（config_store）单元测试。

全部通过 patch CONFIG_FILE 到临时目录，避免污染真实 data/user_config.json。
"""

from unittest.mock import patch

import pytest

from frontend.utils import config_store


@pytest.fixture
def cfg_path(tmp_path):
    """重定向配置文件路径到临时目录，返回路径。"""
    path = tmp_path / "user_config.json"
    with patch.object(config_store, "CONFIG_FILE", path):
        yield path


def test_load_missing_file_returns_empty(cfg_path):
    """配置文件不存在 → 返回空 dict。"""
    assert config_store.load_config() == {}


def test_save_and_load_roundtrip(cfg_path):
    """保存后加载，内容一致。"""
    cfg = {"theme": "light", "provider": "deepseek", "model": "", "api_keys": {"deepseek": "sk-xxx"}, "analysis_options": {}}
    assert config_store.save_config(cfg)
    assert config_store.load_config() == cfg


def test_load_corrupted_json_returns_empty(cfg_path):
    """JSON 损坏 → 返回空 dict，不抛异常。"""
    cfg_path.write_text("{not valid json", encoding="utf-8")
    assert config_store.load_config() == {}


def test_load_non_dict_returns_empty(cfg_path):
    """内容是合法 JSON 但不是 dict → 返回空 dict。"""
    cfg_path.write_text('["a", "b"]', encoding="utf-8")
    assert config_store.load_config() == {}


def test_persist_changed_writes_file(cfg_path):
    """persist 时值与上次保存不同 → 写盘并返回 True。"""
    config_store._last_saved = {}
    state = {"theme": "dark", "provider": "deepseek", "model": "", "api_keys": {"deepseek": "k1"}, "analysis_options": {}, "papers": []}
    assert config_store.persist_from_session(state) is True
    assert cfg_path.exists()
    assert config_store.load_config()["theme"] == "dark"


def test_persist_unchanged_skips_write(cfg_path):
    """persist 时值与上次保存相同 → 不写盘并返回 False。"""
    cfg = {"theme": "dark", "provider": "deepseek", "model": "", "api_keys": {"deepseek": "k1"}, "analysis_options": {}}
    config_store.save_config(cfg)
    config_store.load_config()  # 刷新 _last_saved 缓存

    # 额外键不影响持久化子集比较
    state = {**cfg, "papers": [{"paper_id": "p1"}], "active_paper_id": "p1"}
    assert config_store.persist_from_session(state) is False


def test_persist_subset_only(cfg_path):
    """只保存 PERSISTED_KEYS 子集，不写入非持久化键。"""
    config_store._last_saved = {}
    state = {
        "theme": "terminal", "provider": "claude", "model": "claude-sonnet-5",
        "api_keys": {"claude": "sk-ant-1"}, "analysis_options": {"summary": False},
        "papers": [{"paper_id": "p1"}], "active_paper_id": "p1", "processing": True,
    }
    config_store.persist_from_session(state)
    loaded = config_store.load_config()
    assert loaded.keys() == set(config_store.PERSISTED_KEYS)
    assert loaded["theme"] == "terminal"
    assert "papers" not in loaded
