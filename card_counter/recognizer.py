"""OCR 识别牌面点数。"""

from __future__ import annotations

import re

import cv2
import numpy as np
from rapidocr import RapidOCR

# 匹配点数：优先匹配 10，其次 3~9 与 J/Q/K/A/2
RANK_TOKEN_RE = re.compile(r"10|[3-9JQKA2]")


def parse_ranks(text: str) -> list[str]:
    """从 OCR 文本中提取点数，返回按出现顺序排列的点数列表。"""
    t = (text or "").strip().upper()

    ranks: list[str] = []
    # 独立检测大小王，避免「大王小王」这类合并文本漏掉其中一个
    if "大" in t and "王" in t:
        ranks.append("大王")
    if "小" in t and "王" in t:
        ranks.append("小王")
    if "王" in t and "大" not in t and "小" not in t:
        # 裸「王」无法区分大小，默认按小王处理（可用 mark/unmark 手动纠正）
        ranks.append("小王")

    ranks.extend(RANK_TOKEN_RE.findall(t))
    return ranks


def preprocess(img_bgr: np.ndarray, scale: float = 2.0) -> np.ndarray:
    """放大图像，提升小字号牌面的识别率。"""
    if scale and scale != 1.0:
        return cv2.resize(
            img_bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC
        )
    return img_bgr


class Recognizer:
    """基于 RapidOCR 的牌面识别器。"""

    def __init__(self, config: dict) -> None:
        self.config = config
        self.threshold = float(config["ocr"].get("threshold", 0.5))
        self.scale = float(config["ocr"].get("scale", 2.0))
        self.engine = RapidOCR(params={"Global.log_level": "WARNING"})

    def _detect(self, img_bgr: np.ndarray):
        """返回 (预处理图, boxes, txts, scores)。"""
        proc = preprocess(img_bgr, self.scale)
        result = self.engine(proc, text_score=self.threshold)

        boxes = getattr(result, "boxes", None)
        txts = getattr(result, "txts", None)
        scores = getattr(result, "scores", None)

        boxes = boxes if boxes is not None else np.empty((0, 4, 2))
        txts = tuple(txts) if txts is not None else ()
        scores = tuple(scores) if scores is not None else ()
        return proc, boxes, txts, scores

    def recognize(self, img_bgr: np.ndarray) -> list[str]:
        """识别图像中的点数，返回点数列表。"""
        _, _, txts, scores = self._detect(img_bgr)
        ranks: list[str] = []
        for text, score in zip(txts, scores):
            if score < self.threshold:
                continue
            ranks.extend(parse_ranks(text))
        return ranks

    def debug(self, img_bgr: np.ndarray):
        """返回标注框后的图像与检测列表，用于校准预览。"""
        proc, boxes, txts, scores = self._detect(img_bgr)
        out = proc.copy()
        for box, text, score in zip(boxes, txts, scores):
            pts = np.asarray(box, dtype=np.int32)
            color = (0, 200, 0) if score >= self.threshold else (0, 0, 200)
            cv2.polylines(out, [pts], True, color, 2)
        return out, list(zip(boxes, txts, scores))
