"""终端输出剩余牌统计。"""

from __future__ import annotations

from rich.console import Console
from rich.table import Table
from rich.text import Text

from .deck import RANKS_DESC, TOTAL_PER_RANK, all_ranks

console = Console()

RANK_DISPLAY = {"小王": "小", "大王": "大"}


def render_deck(deck) -> None:
    """打印当前剩余牌统计表。"""
    total = deck.total
    played = deck.total_played()
    remaining = deck.total_remaining()

    console.print()
    console.print(
        f"[bold]剩余 [green]{remaining}[/green] 张  |  "
        f"已出 [red]{played}[/red] 张  |  共 {total} 张[/bold]"
    )

    table = Table(show_header=True, header_style="bold", box=None, padding=(0, 1))
    table.add_column("点数", justify="center")
    table.add_column("剩余", justify="left", min_width=6)
    table.add_column("已出", justify="right", width=6)

    for rank in RANKS_DESC:
        rem = deck.remaining(rank)
        total_for_rank = TOTAL_PER_RANK[rank]
        bar = "█" * rem + "░" * (total_for_rank - rem)
        bar_text = Text(bar, style="green" if rem else "dim")
        played_text = Text(
            str(deck.played[rank]),
            style="red" if deck.played[rank] else "dim",
        )
        table.add_row(RANK_DISPLAY.get(rank, rank), bar_text, played_text)

    console.print(table)

    gone = deck.gone_ranks()
    if gone:
        console.print("[dim]已出完的点数：[/dim]" + " ".join(gone))
    console.print()


def others_remaining_dict(initial_hand, players_played) -> dict[str, int]:
    """另外两家（对手）剩余 = 总张数 - 我初始手牌 - 对手已出（左/右出牌区累计）。"""
    from collections import Counter

    base = Counter(initial_hand)
    opp: Counter = Counter()
    for key in ("plays_left", "plays_right"):
        opp.update(players_played.get(key, {}))

    result: dict[str, int] = {}
    for rank in RANKS_DESC:
        remaining = TOTAL_PER_RANK[rank] - base.get(rank, 0) - opp.get(rank, 0)
        remaining = max(0, remaining)
        if remaining > 0:
            result[rank] = remaining
    return result


def render_others_remaining(my_hand_ranks, players_played) -> None:
    """横向展示另外两家（对手）已出的牌与剩余持有的牌。"""
    from collections import Counter

    opp: Counter = Counter()
    for key in ("plays_left", "plays_right"):
        opp.update(players_played.get(key, {}))
    data = others_remaining_dict(my_hand_ranks, players_played)

    table = Table(show_header=True, header_style="bold", box=None, padding=(0, 1))
    table.add_column("", justify="left")
    for rank in RANKS_DESC:
        table.add_column(RANK_DISPLAY.get(rank, rank), justify="center")
    table.add_column("合计", justify="center", style="bold")

    played_row = [str(opp[rank]) if opp.get(rank) else "-" for rank in RANKS_DESC]
    remain_row = [str(data[rank]) if rank in data else "-" for rank in RANKS_DESC]
    table.add_row("对手已出", *played_row, str(sum(opp.values())))
    table.add_row("对手剩余", *remain_row, str(sum(data.values())))
    console.print(table)


def render_players_played(players_played) -> None:
    """横向展示左边玩家、右边玩家各自的已出牌（按点数张数）。"""
    from collections import Counter

    left = Counter(players_played.get("plays_left", {}))
    right = Counter(players_played.get("plays_right", {}))

    table = Table(show_header=True, header_style="bold", box=None, padding=(0, 1))
    table.add_column("", justify="left")
    for rank in RANKS_DESC:
        table.add_column(RANK_DISPLAY.get(rank, rank), justify="center")
    table.add_column("合计", justify="center", style="bold")

    left_row = [str(left[rank]) if left.get(rank) else "-" for rank in RANKS_DESC]
    right_row = [str(right[rank]) if right.get(rank) else "-" for rank in RANKS_DESC]
    table.add_row("左边玩家", *left_row, str(sum(left.values())))
    table.add_row("右边玩家", *right_row, str(sum(right.values())))
    console.print(table)
