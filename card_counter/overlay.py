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
BOMB_REMAIN = "4"  # 对手剩余 4 张时该点数仍可能成炸弹，格子加粗提示
FONT_FAMILY = "Microsoft YaHei"
MIN_FONT_SIZE = 6
CELL_PAD_X = 10
CELL_PAD_Y = 5
HEADER_SIZE_OFFSET = 1  # 表头字号比正文大一号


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
        self._layout()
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

    def _bold_cells(self, table: list) -> set[tuple[int, int]]:
        """需要加粗的格子：表头整行、对手剩余为 4 张的点数、对手剩余里大小王都在（可能王炸）。"""
        cells = {(0, j) for j in range(len(table[0]))}
        small = 1 + RANKS_DESC.index("小王")
        big = 1 + RANKS_DESC.index("大王")
        for i, row in enumerate(table):
            if i == 0 or row[0] != "对手剩余":
                continue
            for j in range(1, len(row)):
                if row[j] == BOMB_REMAIN:
                    cells.add((i, j))
            if row[small] != "-" and row[big] != "-":
                cells.add((i, small))
                cells.add((i, big))
        return cells

    def _layout(self) -> None:
        """表格大小一次算定：字号取 overlay.font_size，列宽按最宽文字实测，对局中不再变化。"""
        widest = "4x10"
        header = ["记牌器"] + [RANK_DISPLAY.get(rank, rank) for rank in RANKS_DESC] + ["合计已出", "剩余"]
        labels = [
            "对手总牌", "对手剩余", "左边玩家已出（地主）", "右边玩家已出",
            "左边玩家余牌预测", "右边玩家余牌预测", "我",
        ]
        self.capacity = 1 + len(labels)
        worst = [header] + [
            [label] + [widest] * len(RANKS_DESC) + ["20", "37"] for label in labels
        ]

        max_w = self.root.winfo_screenwidth() - 20
        size = self.font_size
        while True:
            font = tkfont.Font(family=FONT_FAMILY, size=size)
            bold = tkfont.Font(family=FONT_FAMILY, size=size, weight="bold")
            head = tkfont.Font(family=FONT_FAMILY, size=size + HEADER_SIZE_OFFSET, weight="bold")
            line_h = max(
                font.metrics("linespace"), bold.metrics("linespace"), head.metrics("linespace")
            ) + CELL_PAD_Y
            widths = []
            for j in range(len(header)):
                body = max(max(font.measure(row[j]), bold.measure(row[j])) for row in worst[1:])
                widths.append(max(body, head.measure(worst[0][j])) + CELL_PAD_X)
            if size <= MIN_FONT_SIZE or sum(widths) <= max_w:
                break
            size -= 1

        self.font = font
        self.bold = bold
        self.head = head
        self.line_h = line_h
        self.edges = [3.0]
        for width in widths:
            self.edges.append(self.edges[-1] + width)

        self.w = int(self.edges[-1]) + 3
        self.h = int(line_h * self.capacity) + 6
        self.canvas.configure(width=self.w, height=self.h)
        self.root.geometry(f"{self.w}x{self.h}+{self.x}+{self.y}")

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

        bold_cells = self._bold_cells(table)
        font, bold, line_h, edges = self.font, self.bold, self.line_h, self.edges
        top = 3
        bottom = top + line_h * self.capacity

        # 浅色底铺满整个表格，盖住下面的游戏画面，保证黑色文字清晰
        self.canvas.create_rectangle(
            edges[0], top, edges[-1], bottom,
            fill=BG_COLOR, outline=BORDER_COLOR, width=2,
        )
        for i in range(1, self.capacity):
            y = top + i * line_h
            self.canvas.create_line(edges[0], y, edges[-1], y, fill=BORDER_COLOR)
        for x in edges[1:-1]:
            self.canvas.create_line(x, top, x, bottom, fill=BORDER_COLOR)

        for i, cells in enumerate(table):
            cy = top + i * line_h + line_h / 2
            label = cells[0]
            self.canvas.create_text(
                edges[0] + CELL_PAD_X / 2, cy, text=label, anchor="w",
                fill=self._cell_color(label, label),
                font=self.head if i == 0 else (bold if (i, 0) in bold_cells else font),
            )
            for j, text in enumerate(cells[1:], start=1):
                cx = (edges[j] + edges[j + 1]) / 2
                self.canvas.create_text(
                    cx, cy, text=text, anchor="center",
                    fill=self._cell_color(label, text),
                    font=self.head if i == 0 else (bold if (i, j) in bold_cells else font),
                )

        self.root.update()

    def close(self) -> None:
        self.root.destroy()
