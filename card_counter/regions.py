"""区域裁剪与鼠标框选。"""

from __future__ import annotations

import cv2
import numpy as np

# 4 个牌面识别区域
CARD_REGIONS = [
    ("my_hand", "我的手牌区"),
    ("plays_left", "左边出牌区"),
    ("plays_right", "右边出牌区"),
    ("bottom", "底牌区"),
]

# 2 个剩余张数区域（识别数字 17/20，判断地主）
DIZHU_REGIONS = [
    ("dizhu_left", "左边剩余张数"),
    ("dizhu_right", "右边剩余张数"),
]

# pick 时依次框选全部区域（4 牌区 + 2 剩余张数区 + 记牌器浮层位置）
REGION_DEFS = CARD_REGIONS + DIZHU_REGIONS
PICK_DEFS = REGION_DEFS + [("overlay", "记牌器浮层位置")]


def region_rect(img, frac: dict) -> tuple[int, int, int, int]:
    """按相对比例返回绝对矩形 (x, y, w, h)。"""
    h, w = img.shape[:2]
    x = int(round(frac.get("left", 0.0) * w))
    y = int(round(frac.get("top", 0.0) * h))
    rw = int(round(frac.get("width", 1.0) * w))
    rh = int(round(frac.get("height", 1.0) * h))
    x = max(0, min(x, w - 1))
    y = max(0, min(y, h - 1))
    rw = max(1, min(rw, w - x))
    rh = max(1, min(rh, h - y))
    return x, y, rw, rh


def crop_region(img, frac: dict):
    """按相对比例裁剪，返回 (子图, 左偏移, 上偏移)。"""
    x, y, rw, rh = region_rect(img, frac)
    return img[y:y + rh, x:x + rw], x, y


def pick_regions(img, existing: dict | None) -> dict:
    """GUI 依次框选各区域，返回更新后的字典（比例值）。

    操作：拖动框选 → Enter 确认 → 自动下一个；n 跳过；r 重画；Esc 退出。
    """
    h, w = img.shape[:2]
    max_w = 1360
    scale = min(1.0, max_w / w)
    disp_w = max(1, int(round(w * scale)))
    disp_h = max(1, int(round(h * scale)))
    disp = cv2.resize(img, (disp_w, disp_h))

    results = dict(existing or {})
    idx = 0
    announced = -1
    rect: tuple[int, int, int, int] | None = None
    drawing = False
    start = (0, 0)

    win = "区域框选"
    cv2.namedWindow(win, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(win, disp_w, disp_h)

    def draw() -> None:
        canvas = disp.copy()
        key, label = PICK_DEFS[idx]
        old = results.get(key)
        if old:
            ox = int(round(old["left"] * disp_w))
            oy = int(round(old["top"] * disp_h))
            ow = int(round(old["width"] * disp_w))
            oh = int(round(old["height"] * disp_h))
            cv2.rectangle(canvas, (ox, oy), (ox + ow, oy + oh), (255, 150, 0), 2)
        if rect:
            x, y, rw, rh = rect
            cv2.rectangle(canvas, (x, y), (x + rw, y + rh), (0, 255, 0), 2)
        cv2.rectangle(canvas, (0, 0), (disp_w, 34), (0, 0, 0), -1)
        cv2.putText(
            canvas, f"[{idx + 1}/{len(PICK_DEFS)}] {label}",
            (8, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2,
        )
        cv2.putText(
            canvas, "拖动框选 | Enter确认 | n跳过 | r重画 | Esc退出",
            (8, disp_h - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1,
        )
        cv2.imshow(win, canvas)

    def on_mouse(event, mx, my, flags, param) -> None:
        nonlocal drawing, start, rect
        if event == cv2.EVENT_LBUTTONDOWN:
            drawing = True
            start = (mx, my)
            rect = (mx, my, 0, 0)
        elif event == cv2.EVENT_MOUSEMOVE and drawing:
            x0, y0 = start
            rect = (min(x0, mx), min(y0, my), abs(mx - x0), abs(my - y0))
        elif event == cv2.EVENT_LBUTTONUP:
            drawing = False
            x0, y0 = start
            rect = (min(x0, mx), min(y0, my), abs(mx - x0), abs(my - y0))

    cv2.setMouseCallback(win, on_mouse)

    try:
        while idx < len(PICK_DEFS):
            if idx != announced:
                announced = idx
                print(f"\n[{idx + 1}/{len(PICK_DEFS)}] 请框选：{PICK_DEFS[idx][1]}")
            draw()
            key = cv2.waitKey(30) & 0xFF
            if key in (13, 32):  # Enter / Space 确认
                k, label = PICK_DEFS[idx]
                if rect and rect[2] >= 2 and rect[3] >= 2:
                    x, y, rw, rh = rect
                    results[k] = {
                        "left": round(x / disp_w, 4),
                        "top": round(y / disp_h, 4),
                        "width": round(rw / disp_w, 4),
                        "height": round(rh / disp_h, 4),
                    }
                    print(f"  已记录 {label}")
                else:
                    print(f"  跳过 {label}（未框选）")
                idx += 1
                rect = None
            elif key == ord("n"):
                idx += 1
                rect = None
            elif key == ord("r"):
                rect = None
            elif key == 27:  # Esc
                break
    finally:
        cv2.destroyWindow(win)

    return results
