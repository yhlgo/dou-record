"""配置加载、合并与保存。"""

from __future__ import annotations

import os

import yaml

DEFAULT_CONFIG: dict = {
    "window": {"title": ""},
    "capture": {"x": None, "y": None, "width": None, "height": None},
    "monitor": {"interval": 1.0, "confirm_frames": 2},
    "overlay": {
        "enabled": True,
        "left": 0.02,
        "top": 0.55,
        "width": 0.34,
        "height": 0.30,
        "font_size": 10,
    },
    "matcher": {
        "templates_dir": "templates",
        "threshold": 0.7,
        "nms_iou": 0.3,
        "scales": [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 2.0],
    },
    "regions": {
        "my_hand": {"left": 0.15, "top": 0.70, "width": 0.70, "height": 0.25},
        "plays_left": {"left": 0.03, "top": 0.30, "width": 0.42, "height": 0.30},
        "plays_right": {"left": 0.55, "top": 0.30, "width": 0.42, "height": 0.30},
        "bottom": {"left": 0.38, "top": 0.03, "width": 0.24, "height": 0.15},
        "dizhu_left": {"left": 0.02, "top": 0.30, "width": 0.12, "height": 0.10},
        "dizhu_right": {"left": 0.86, "top": 0.30, "width": 0.12, "height": 0.10},
    },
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
