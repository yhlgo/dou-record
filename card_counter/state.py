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


def load_state(path: str) -> tuple[Deck, dict[str, dict[str, int]], dict]:
    """读取牌堆、各玩家已出牌累计，以及地主/对局状态。"""
    deck = Deck()
    players_played: dict[str, dict[str, int]] = {}
    meta = {"dizhu": None, "in_game": False, "history": [], "my_initial": None, "bottom_cards": None, "bottom_played": []}
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        for rank, count in data.get("played", {}).items():
            if str(rank) in deck.played:
                deck.played[str(rank)] = int(count)
        for pos, counts in (data.get("players_played", {}) or {}).items():
            players_played[str(pos)] = {str(r): int(c) for r, c in counts.items()}
        meta["dizhu"] = data.get("dizhu")
        meta["in_game"] = bool(data.get("in_game", False))
        meta["history"] = data.get("history", []) or []
        meta["my_initial"] = data.get("my_initial")
        meta["bottom_cards"] = data.get("bottom_cards")
        meta["bottom_played"] = data.get("bottom_played", []) or []
    return deck, players_played, meta


def save_state(path: str, deck: Deck, players_played: dict[str, dict[str, int]], meta: dict) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "played": deck.played,
                "players_played": players_played,
                "dizhu": meta.get("dizhu"),
                "in_game": meta.get("in_game", False),
                "history": meta.get("history", []),
                "my_initial": meta.get("my_initial"),
                "bottom_cards": meta.get("bottom_cards"),
                "bottom_played": meta.get("bottom_played", []),
            },
            f, ensure_ascii=False, indent=2,
        )
