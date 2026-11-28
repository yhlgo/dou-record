"""连续监控：截图 -> 模板匹配 -> 帧差去重 -> 记牌。"""

from __future__ import annotations

import time
from collections import Counter

from .deck import TOTAL_PER_RANK


class Monitor:
    """循环抓帧识别，把新出现的牌记录到 Deck。"""

    def __init__(self, capture, recognizer, deck, config: dict, on_update=None) -> None:
        self.capture = capture
        self.recognizer = recognizer
        self.deck = deck
        self.config = config
        self.on_update = on_update

        self.interval = float(config["monitor"]["interval"])
        self.confirm_frames = max(1, int(config["monitor"]["confirm_frames"]))

        # 桌上已确认稳定的点数集合
        self.stable: Counter = Counter()
        # 待确认的增加项：rank -> [目标张数, 已持续帧数]
        self.candidates: dict[str, list[int]] = {}
        self._running = False

    def step(self) -> list[str]:
        """抓一帧并处理，返回本帧新确认的出牌列表。"""
        img = self.capture.grab()
        ranks = self.recognizer.recognize(img)
        current = Counter(ranks)

        newly: list[str] = []
        seen = set(current) | set(self.stable) | set(self.candidates)
        for rank in seen:
            cur = current.get(rank, 0)
            prev = self.stable.get(rank, 0)

            if cur > prev:
                # 桌上该点数变多，需要连续确认帧数才记为新出牌，避免闪烁误判
                cand = self.candidates.get(rank)
                if cand is not None and cand[0] == cur:
                    cand[1] += 1
                else:
                    cand = [cur, 1]
                    self.candidates[rank] = cand

                if cand[1] >= self.confirm_frames:
                    added = self._safe_mark(rank, cur - prev)
                    self.stable[rank] = cur
                    self.candidates.pop(rank, None)
                    if added:
                        newly.extend([rank] * added)
            else:
                # 桌上该点数减少或消失，立即更新基准
                if cur == 0:
                    self.stable.pop(rank, None)
                else:
                    self.stable[rank] = cur
                self.candidates.pop(rank, None)

        return newly

    def _safe_mark(self, rank: str, count: int) -> int:
        """记录出牌，若超过牌堆上限则截断，返回实际记录数。"""
        if rank not in TOTAL_PER_RANK:
            return 0
        available = TOTAL_PER_RANK[rank] - self.deck.played[rank]
        added = min(count, available)
        if added > 0:
            self.deck.mark(rank, added)
        return added

    def run(self) -> None:
        """进入监控循环，直到 stop() 或外部中断。"""
        self._running = True
        while self._running:
            try:
                newly = self.step()
            except Exception as exc:  # 抓屏/OCR 偶发异常不应中断监控
                print(f"[监控错误] {exc}")
                newly = []

            if newly and self.on_update:
                self.on_update(newly)

            time.sleep(self.interval)

    def stop(self) -> None:
        self._running = False
