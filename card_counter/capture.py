"""屏幕与窗口截图。"""

from __future__ import annotations

import ctypes

import numpy as np
from mss import mss


def set_dpi_aware() -> None:
    """让进程感知 DPI，使窗口坐标与物理像素一致（高分屏下避免错位）。"""
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


set_dpi_aware()


def list_windows() -> list[tuple[int, str]]:
    """列出所有可见且有标题的顶层窗口 (hwnd, title)。"""
    import win32gui

    windows: list[tuple[int, str]] = []

    def callback(hwnd, _):
        if win32gui.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if title.strip():
                windows.append((hwnd, title))

    win32gui.EnumWindows(callback, None)
    return windows


def find_window(title_substr: str) -> list[tuple[int, str]]:
    """按标题子串（忽略大小写）查找可见窗口。"""
    import win32gui

    target = title_substr.lower()
    matches: list[tuple[int, str]] = []

    def callback(hwnd, _):
        if win32gui.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if target in title.lower():
                matches.append((hwnd, title))

    win32gui.EnumWindows(callback, None)
    return matches


def window_rect(hwnd: int) -> tuple[int, int, int, int]:
    """返回窗口矩形 (x, y, width, height)。"""
    import win32gui

    left, top, right, bottom = win32gui.GetWindowRect(hwnd)
    return left, top, right - left, bottom - top


class Capture:
    """按配置抓取屏幕或窗口区域，返回 BGR 图像。"""

    def __init__(self, config: dict) -> None:
        self.config = config
        self._sct = mss()

    def resolve_region(self) -> dict:
        """解析截图区域 {left, top, width, height}。"""
        cap = self.config["capture"]
        x, y, w, h = cap["x"], cap["y"], cap["width"], cap["height"]

        if None in (x, y, w, h):
            title = self.config["window"]["title"]
            if title:
                matches = find_window(title)
                if not matches:
                    raise RuntimeError(f"未找到标题包含「{title}」的窗口")
                hwnd, _ = matches[0]
                x, y, w, h = window_rect(hwnd)
            else:
                # 默认截取主显示器
                monitor = self._sct.monitors[1] if len(self._sct.monitors) > 1 else self._sct.monitors[0]
                x, y = monitor["left"], monitor["top"]
                w, h = monitor["width"], monitor["height"]

        return {"left": int(x), "top": int(y), "width": int(w), "height": int(h)}

    def grab(self) -> np.ndarray:
        """截取一帧，返回 BGR 格式的 numpy 数组。"""
        region = self.resolve_region()
        shot = self._sct.grab(region)
        img = np.asarray(shot)  # BGRA
        return img[:, :, :3]  # 去掉 alpha 通道 -> BGR
