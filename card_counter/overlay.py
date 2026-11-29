"""把记牌器叠加到游戏画面上的透明浮层。"""

from __future__ import annotations

import ctypes
import tkinter as tk
import tkinter.font as tkfont

from .config import save_config
from .deck import RANKS_DESC
from .display import RANK_DISPLAY

# 透明色键：浮层里这个颜色的像素会被抠掉，只剩表格线与文字可见
KEY_COLOR = "#010203"
BORDER_COLOR = "#8b93a1"
BG_COLOR = "#ffe9f0"
TEXT_COLOR = "#000000"
RED_COLOR = "#ff0000"
PRED_RED_CODE = 5  # 余牌预测概率码大于该值（>50%）显示红色
FONT_FAMILY = "Microsoft YaHei"
MIN_FONT_SIZE = 6
CELL_PAD_X = 10
CELL_PAD_Y = 5


class Overlay:
    """无边框、置顶的浮层表格，坐标为 config 的 overlay 段（相对截图区域的比例）。"""

    def __init__(self, cfg: dict, config_path: str = "config.yaml") -> None:
        self.cfg = cfg
        self.config_path = config_path
        ov = cfg.get("overlay", {})
        cap = cfg.get("capture", {})
        cx = float(cap.get("x") or 0)
        cy = float(cap.get("y") or 0)
        cw = float(cap.get("width") or 1920)
        ch = float(cap.get("height") or 1080)
        self.cap = (cx, cy, cw, ch)

        left = float(ov.get("left", 0.02))
        top = float(ov.get("top", 0.55))
        width = float(ov.get("width", 0.34))
        height = float(ov.get("height", 0.30))
        self.font_size = int(ov.get("font_size", 10))

        self.x = int(cx + left * cw)
        self.y = int(cy + top * ch)
        self.w = int(width * cw)
        self.h = int(height * ch)

        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-transparentcolor", KEY_COLOR)
        self.root.configure(bg=KEY_COLOR)
        self.root.geometry(f"{self.w}x{self.h}+{self.x}+{self.y}")

        self.canvas = tk.Canvas(
            self.root, width=self.w, height=self.h,
            bg=KEY_COLOR, highlightthickness=0, bd=0,
        )
        self.canvas.pack()
        self._make_overlay_window()
        self._drag_origin = None
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_motion)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.root.update()

    def _make_overlay_window(self) -> None:
        """只加 WS_EX_LAYERED：色键像素对鼠标透明（不挡游戏），画出来的表格线/文字可以拖动。"""
        hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
        style = ctypes.windll.user32.GetWindowLongW(hwnd, -20)
        ctypes.windll.user32.SetWindowLongW(hwnd, -20, style | 0x00080000)

    def _on_press(self, event) -> None:
        self._drag_origin = (event.x_root, event.y_root, self.x, self.y)

    def _on_motion(self, event) -> None:
        if self._drag_origin is None:
            return
        sx, sy, ox, oy = self._drag_origin
        self.x = ox + event.x_root - sx
        self.y = oy + event.y_root - sy
        self.root.geometry(f"{self.w}x{self.h}+{self.x}+{self.y}")

    def _on_release(self, event) -> None:
        if self._drag_origin is None:
            return
        start = self._drag_origin
        self._drag_origin = None
        if (self.x, self.y) == (start[2], start[3]):
            return
        cx, cy, cw, ch = self.cap
        ov = self.cfg.setdefault("overlay", {})
        ov["left"] = round((self.x - cx) / cw, 4)
        ov["top"] = round((self.y - cy) / ch, 4)
        save_config(self.config_path, self.cfg)
        print(f"浮层位置已保存：left {ov['left']}  top {ov['top']}")

    def pump(self) -> None:
        """处理鼠标等事件，让拖拽在监控循环里也能实时响应。"""
        self.root.update()

    def _cell_color(self, label: str, text: str) -> str:
        """对手剩余整行红色；余牌预测里概率码大于 5（>50%）的格子红色。"""
        if label == "对手剩余":
            return RED_COLOR
        if "余牌预测" in label and "x" in text:
            code = text.rsplit("x", 1)[-1]
            if code.isdigit() and int(code) > PRED_RED_CODE:
                return RED_COLOR
        return TEXT_COLOR

    def _fit(self, table: list) -> tuple[tkfont.Font, int, list[float]]:
        """按文字实际宽度排版：表头用粗体，字号在装不下时逐级缩小，保证边框包住所有文字。"""
        avail_w = self.w - 6
        avail_h = self.h - 6
        size = self.font_size
        while True:
            font = tkfont.Font(family=FONT_FAMILY, size=size)
            bold = tkfont.Font(family=FONT_FAMILY, size=size, weight="bold")
            line_h = max(font.metrics("linespace"), bold.metrics("linespace")) + CELL_PAD_Y
            widths = [
                max((bold if i == 0 else font).measure(row[j]) for i, row in enumerate(table))
                + CELL_PAD_X
                for j in range(len(table[0]))
            ]
            if size <= MIN_FONT_SIZE or (
                sum(widths) <= avail_w and line_h * len(table) <= avail_h
            ):
                break
            size -= 1

        scale = avail_w / sum(widths)
        edges = [3.0]
        for width in widths:
            edges.append(edges[-1] + width * scale)
        return font, bold, line_h, edges

    def update(self, rows: list) -> None:
        """按记牌器行数据重绘浮层表格。"""
        self.canvas.delete("all")

        header = ["记牌器"] + [RANK_DISPLAY.get(rank, rank) for rank in RANKS_DESC] + ["合计已出", "剩余"]
        table = [header]
        for row in rows:
            if row is None:
                continue
            label, values, played_total, remaining = row
            table.append([label, *values, played_total, remaining])

        font, bold, line_h, edges = self._fit(table)
        top = 3
        bottom = top + line_h * len(table)

        # 浅色底铺满整个表格，盖住下面的游戏画面，保证黑色文字清晰
        self.canvas.create_rectangle(
            edges[0], top, edges[-1], bottom,
            fill=BG_COLOR, outline=BORDER_COLOR, width=2,
        )
        for i in range(1, len(table)):
            y = top + i * line_h
            self.canvas.create_line(edges[0], y, edges[-1], y, fill=BORDER_COLOR)
        for x in edges[1:-1]:
            self.canvas.create_line(x, top, x, bottom, fill=BORDER_COLOR)

        for i, cells in enumerate(table):
            cy = top + i * line_h + line_h / 2
            label = cells[0]
            cell_font = bold if i == 0 else font
            self.canvas.create_text(
                edges[0] + CELL_PAD_X / 2, cy, text=label, anchor="w",
                fill=self._cell_color(label, label), font=cell_font,
            )
            for j, text in enumerate(cells[1:], start=1):
                cx = (edges[j] + edges[j + 1]) / 2
                self.canvas.create_text(
                    cx, cy, text=text, anchor="center",
                    fill=self._cell_color(label, text), font=cell_font,
                )

        self.root.update()

    def close(self) -> None:
        self.root.destroy()
