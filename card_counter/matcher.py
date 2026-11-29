"""模板匹配识别牌面点数。"""

from __future__ import annotations

import os

import cv2
import numpy as np

from .deck import all_ranks

# 点数 -> 模板文件名（不含扩展名）
TEMPLATE_FILES = {
    "3": "3", "4": "4", "5": "5", "6": "6", "7": "7",
    "8": "8", "9": "9", "10": "10",
    "J": "J", "Q": "Q", "K": "K", "A": "A", "2": "2",
    "小王": "xiaowang", "大王": "dawang",
    "20": "num20", "17": "num17",
}

# 牌点数集合（不含地主标记），detect 只匹配这些
CARD_RANKS_SET = set(all_ranks())


class Matcher:
    """基于 OpenCV matchTemplate 的牌面识别器。"""

    def __init__(self, config: dict) -> None:
        mc = config.get("matcher", {})
        self.templates_dir = mc.get("templates_dir", "templates")
        self.threshold = float(mc.get("threshold", 0.8))
        self.nms_iou = float(mc.get("nms_iou", 0.3))
        self.scales = [float(s) for s in mc.get("scales", [1.0])]
        self.templates: dict[str, list[np.ndarray]] = {}
        self._load()

    def _load(self) -> None:
        self.templates = {}
        for rank, fname in TEMPLATE_FILES.items():
            path = os.path.join(self.templates_dir, f"{fname}.png")
            if not os.path.exists(path):
                continue
            tmpl = cv2.imread(path, cv2.IMREAD_COLOR)
            if tmpl is None:
                continue
            # 预先按各尺度缩放好模板，避免每次匹配重复缩放
            scaled = []
            for scale in self.scales:
                if scale != 1.0:
                    th = max(1, int(tmpl.shape[0] * scale))
                    tw = max(1, int(tmpl.shape[1] * scale))
                    t = cv2.resize(tmpl, (tw, th), interpolation=cv2.INTER_AREA)
                else:
                    t = tmpl
                # 缩放后过小的模板信息量太少，会到处凑假高分，直接丢弃
                if min(t.shape[:2]) >= 10:
                    scaled.append(t)
            if scaled:
                self.templates[rank] = scaled

    @property
    def ready(self) -> bool:
        return len(self.templates) > 0

    def missing_templates(self) -> list[str]:
        """返回尚未采集模板的点数。"""
        return [rank for rank in all_ranks() if rank not in self.templates]

    def detect(self, img_bgr: np.ndarray) -> list[tuple]:
        """返回匹配结果 (rank, score, x, y, w, h)，按分数降序、已做 NMS 去重。"""
        detections: list[tuple] = []
        ih, iw = img_bgr.shape[:2]
        for rank, tmpls in self.templates.items():
            if rank not in CARD_RANKS_SET:
                continue  # 只匹配牌点数，跳过地主等标记模板
            for t in tmpls:
                th, tw = t.shape[:2]
                if ih < th or iw < tw:
                    continue
                res = cv2.matchTemplate(img_bgr, t, cv2.TM_CCOEFF_NORMED)
                ys, xs = np.where(res >= self.threshold)
                for y, x in zip(ys.tolist(), xs.tolist()):
                    detections.append(
                        (rank, float(res[y, x]), int(x), int(y), tw, th)
                    )
        detections.sort(key=lambda d: d[1], reverse=True)
        return self._nms(detections)

    def recognize(self, img_bgr: np.ndarray) -> list[str]:
        """返回识别到的点数列表。"""
        return [rank for rank, *_ in self.detect(img_bgr)]

    def _match_one(self, img_bgr: np.ndarray, rank: str) -> list[tuple]:
        """只匹配单个模板（如地主标记）。"""
        dets: list[tuple] = []
        ih, iw = img_bgr.shape[:2]
        for t in self.templates.get(rank, []):
            th, tw = t.shape[:2]
            if ih < th or iw < tw:
                continue
            res = cv2.matchTemplate(img_bgr, t, cv2.TM_CCOEFF_NORMED)
            ys, xs = np.where(res >= self.threshold)
            for y, x in zip(ys.tolist(), xs.tolist()):
                dets.append((rank, float(res[y, x]), int(x), int(y), tw, th))
        dets.sort(key=lambda d: d[1], reverse=True)
        return dets

    def read_initial_count(self, img_bgr: np.ndarray) -> int | None:
        """读取剩余张数区域数字：匹配到 '20' 返回 20（地主），'17' 返回 17（农民）。"""
        for num in (20, 17):
            key = str(num)
            if key in self.templates and self._match_one(img_bgr, key):
                return num
        return None

    def _nms(self, detections: list[tuple]) -> list[tuple]:
        keep: list[tuple] = []
        for det in detections:
            if not any(self._iou(det, k) > self.nms_iou for k in keep):
                keep.append(det)
        return keep

    @staticmethod
    def _iou(a: tuple, b: tuple) -> float:
        _, _, ax, ay, aw, ah = a
        _, _, bx, by, bw, bh = b
        x1, y1 = max(ax, bx), max(ay, by)
        x2, y2 = min(ax + aw, bx + bw), min(ay + ah, by + bh)
        if x2 <= x1 or y2 <= y1:
            return 0.0
        inter = (x2 - x1) * (y2 - y1)
        union = aw * ah + bw * bh - inter
        return inter / union if union > 0 else 0.0
