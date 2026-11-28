"""模板采集：GUI 框选保存牌面模板。"""

from __future__ import annotations

import os

import cv2

from .deck import all_ranks
from .matcher import TEMPLATE_FILES


def collect_templates(img, out_dir: str = "templates") -> int:
    """打开窗口依次框选各点数牌面，保存为模板。返回采集到的数量。"""
    os.makedirs(out_dir, exist_ok=True)
    h, w = img.shape[:2]

    # 缩放到合适宽度显示
    max_w = 1360
    scale = min(1.0, max_w / w)
    disp_w = max(1, int(round(w * scale)))
    disp_h = max(1, int(round(h * scale)))
    disp = cv2.resize(img, (disp_w, disp_h))

    targets = all_ranks() + ["20", "17"]
    ranks = [
        r for r in targets
        if not os.path.exists(os.path.join(out_dir, f"{TEMPLATE_FILES[r]}.png"))
    ]
    if not ranks:
        print("所有模板已存在，无需采集。")
        return 0
    idx = 0
    announced = -1  # 已在终端提示过的下标
    rect: tuple[int, int, int, int] | None = None
    drawing = False
    start = (0, 0)
    count = 0

    win = "模板采集"
    cv2.namedWindow(win, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(win, disp_w, disp_h)

    def draw() -> None:
        canvas = disp.copy()
        if rect:
            x, y, rw, rh = rect
            cv2.rectangle(canvas, (x, y), (x + rw, y + rh), (0, 255, 0), 2)
        cv2.rectangle(canvas, (0, 0), (disp_w, 34), (0, 0, 0), -1)
        cv2.putText(
            canvas, f"[{idx + 1}/{len(ranks)}] 框选 {ranks[idx]}",
            (8, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2,
        )
        cv2.putText(
            canvas, "框选牌面 | Enter保存 | n跳过 | r重画 | Esc退出",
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
        while idx < len(ranks):
            if idx != announced:
                announced = idx
                print(f"\n[{idx + 1}/{len(ranks)}] 请框选：{ranks[idx]}")
            draw()
            key = cv2.waitKey(30) & 0xFF
            if key in (13, 32):  # Enter / Space 保存
                rank = ranks[idx]
                if rect and rect[2] >= 2 and rect[3] >= 2:
                    x, y, rw, rh = rect
                    px = int(round(x / scale))
                    py = int(round(y / scale))
                    pw = int(round(rw / scale))
                    ph = int(round(rh / scale))
                    crop = img[py:py + ph, px:px + pw]
                    fname = TEMPLATE_FILES[rank]
                    cv2.imwrite(os.path.join(out_dir, f"{fname}.png"), crop)
                    print(f"  已保存 {rank} -> {fname}.png ({pw}x{ph})")
                    count += 1
                else:
                    print(f"  跳过 {rank}（未框选）")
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

    return count
