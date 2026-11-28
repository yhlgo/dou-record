"""配置加载、合并与保存。"""

from __future__ import annotations

import os

import yaml

DEFAULT_CONFIG: dict = {
    "window": {"title": ""},
    "capture": {"x": None, "y": None, "width": None, "height": None},
    "monitor": {"interval": 1.0, "confirm_frames": 2},
    "ocr": {"scale": 2.0, "threshold": 0.5},
    "state": {"file": "state.json"},
}


def deep_merge(base: dict, override: dict) -> dict:
    """递归合并两个字典，override 优先。"""
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def load_config(path: str = "config.yaml") -> dict:
    cfg = DEFAULT_CONFIG
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        cfg = deep_merge(cfg, data)
    return cfg


def save_config(path: str, cfg: dict) -> None:
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f, allow_unicode=True, sort_keys=False)
