"""斗地主牌堆模型与剩余牌统计。

一副斗地主牌共 54 张：13 个点数 × 4 种花色 = 52 张，加上大王、小王各 1 张。
点数从小到大：3, 4, 5, 6, 7, 8, 9, 10, J, Q, K, A, 2, 小王, 大王。
"""

from __future__ import annotations

RANKS = ["3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A", "2"]
SUITS = ["♠", "♥", "♣", "♦"]  # 黑桃、红桃、梅花、方块
JOKERS = ["小王", "大王"]

# 每个点数在整副牌中的张数：普通牌各 4 张，王各 1 张
TOTAL_PER_RANK = {**{rank: 4 for rank in RANKS}, **{joker: 1 for joker in JOKERS}}
TOTAL_CARDS = sum(TOTAL_PER_RANK.values())


def all_ranks() -> list[str]:
    """返回按大小排序的全部点数（含王）。"""
    return RANKS + JOKERS


# 从大到小的点数顺序：大王, 小王, 2, A, K, Q, J, 10, ..., 3
RANKS_DESC = list(reversed(all_ranks()))
_RANK_ORDER_DESC = {rank: i for i, rank in enumerate(RANKS_DESC)}


def sort_ranks_desc(ranks: list[str]) -> list[str]:
    """按牌的大小从大到小排序。"""
    return sorted(ranks, key=lambda r: _RANK_ORDER_DESC.get(r, len(RANKS_DESC)))


class Deck:
    """维护已出牌数量并计算剩余牌。"""

    def __init__(self) -> None:
        self.played: dict[str, int] = {rank: 0 for rank in all_ranks()}

    # ---- 基本统计 ----
    @property
    def total(self) -> int:
        return TOTAL_CARDS

    def remaining(self, rank: str) -> int:
        return TOTAL_PER_RANK[rank] - self.played[rank]

    def total_played(self) -> int:
        return sum(self.played.values())

    def total_remaining(self) -> int:
        return self.total - self.total_played()

    # ---- 记牌操作 ----
    def mark(self, rank: str, count: int = 1) -> "Deck":
        """记录出牌。"""
        if rank not in TOTAL_PER_RANK:
            raise ValueError(f"未知点数：{rank!r}（可选：{all_ranks()}）")
        new = self.played[rank] + count
        if new > TOTAL_PER_RANK[rank]:
            raise ValueError(
                f"{rank} 已出 {self.played[rank]} 张，最多 {TOTAL_PER_RANK[rank]} 张"
            )
        self.played[rank] = new
        return self

    def unmark(self, rank: str, count: int = 1) -> "Deck":
        """撤销出牌。"""
        if rank not in TOTAL_PER_RANK:
            raise ValueError(f"未知点数：{rank!r}")
        new = self.played[rank] - count
        if new < 0:
            raise ValueError(f"{rank} 已出张数不能为负")
        self.played[rank] = new
        return self

    def reset(self) -> "Deck":
        self.played = {rank: 0 for rank in all_ranks()}
        return self

    # ---- 结果查询 ----
    def played_ranks(self) -> dict[str, int]:
        """已出的点数及张数（只含已出过的）。"""
        return {r: c for r, c in self.played.items() if c > 0}

    def remaining_ranks(self) -> dict[str, int]:
        """剩余的点数及张数（只含还有剩余的）。"""
        return {r: self.remaining(r) for r in all_ranks() if self.remaining(r) > 0}

    def gone_ranks(self) -> list[str]:
        """已经出完的点数。"""
        return [r for r in all_ranks() if self.remaining(r) == 0]

    def snapshot(self) -> dict:
        return {
            "played": dict(self.played),
            "total_played": self.total_played(),
            "total_remaining": self.total_remaining(),
        }
