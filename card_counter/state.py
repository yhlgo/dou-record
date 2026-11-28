"""记牌状态持久化。"""

from __future__ import annotations

import json
import os

from .deck import Deck


def load_played(path: str) -> dict[str, int]:
    """从状态文件读取已出牌计数，文件不存在则返回空字典。"""
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    played = data.get("played", {})
    return {str(rank): int(count) for rank, count in played.items() if int(count) > 0}


def load_deck(path: str) -> Deck:
    """根据状态文件构造 Deck。"""
    deck = Deck()
    for rank, count in load_played(path).items():
        if rank in deck.played:
            deck.played[rank] = count
    return deck


def save_deck(path: str, deck: Deck) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"played": deck.played}, f, ensure_ascii=False, indent=2)
