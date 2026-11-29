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


def build_played_rows(
    players_played, pos_initial, initial_hand=None, my_played=None, my_remaining=None
) -> list:
    """构造记牌器行数据：每行 (标签, 各点数文本, 合计已出, 剩余)，None 表示空行。"""
    from collections import Counter

    left = Counter(players_played.get("plays_left", {}))
    right = Counter(players_played.get("plays_right", {}))
    others = others_remaining_dict(initial_hand or [], players_played)
    rows: list = []

    # 对手总牌（第一行）= 总张数 - 我初始手牌（对手开局合计持有）
    init_cnt = Counter(initial_hand or [])
    total_vals = [str(TOTAL_PER_RANK[rank] - init_cnt.get(rank, 0)) for rank in RANKS_DESC]
    rows.append(("对手总牌", total_vals, "-", str(sum(TOTAL_PER_RANK[r] - init_cnt.get(r, 0) for r in RANKS_DESC))))
    rows.append(None)

    # 对手剩余
    remain_row = [str(others[rank]) if rank in others else "-" for rank in RANKS_DESC]
    rows.append(("对手剩余", remain_row, "-", str(sum(others.values()))))
    rows.append(None)

    left_init = pos_initial.get("dizhu_left", 17)
    right_init = pos_initial.get("dizhu_right", 17)
    left_rem = max(0, left_init - sum(left.values()))
    right_rem = max(0, right_init - sum(right.values()))

    left_pred: dict[str, str] = {}
    right_pred: dict[str, str] = {}
    for rank in RANKS_DESC:
        n = others.get(rank, 0)
        if n <= 0:
            continue
        if left_rem == 0:
            p_left = 0
        elif right_rem == 0:
            p_left = 100
        elif left.get(rank, 0) > 0 and right.get(rank, 0) == 0:
            # 左边出过该点数：出得越多，剩余越可能在右边
            lp_cnt = left.get(rank, 0)
            p_left = 100 - min(90, 70 + (lp_cnt - 1) * 10)
        elif right.get(rank, 0) > 0 and left.get(rank, 0) == 0:
            # 右边出过该点数：出得越多，剩余越可能在左边
            rp_cnt = right.get(rank, 0)
            p_left = min(90, 70 + (rp_cnt - 1) * 10)
        else:
            p_left = 50
        left_pred[rank] = f"{n}x{p_left // 10}" if p_left > 50 else "x"
        right_pred[rank] = f"{n}x{(100 - p_left) // 10}" if (100 - p_left) > 50 else "x"

    entries = (
        ("左边玩家", left, left_init, left_pred, left_rem),
        ("右边玩家", right, right_init, right_pred, right_rem),
    )

    for label, cnt, init, pred, rem in entries:
        row = [str(cnt[rank]) if cnt.get(rank) else "-" for rank in RANKS_DESC]
        played_total = sum(cnt.values())
        label_disp = f"{label}已出（地主）" if init == 20 else f"{label}已出"
        rows.append((label_disp, row, str(played_total), str(rem)))

    for label, cnt, init, pred, rem in entries:
        pred_row = [pred[rank] if rank in pred else "-" for rank in RANKS_DESC]
        rows.append((f"{label}余牌预测", pred_row, "-", str(rem)))

    rows.append(None)
    rows.append(None)

    if my_played is not None:
        row = [str(my_played[rank]) if my_played.get(rank) else "-" for rank in RANKS_DESC]
        played_total = sum(my_played.values())
        remaining = my_remaining if my_remaining is not None else 0
        rows.append(("我", row, str(played_total), str(remaining)))

    return rows


def render_players_played(players_played, pos_initial, initial_hand=None, my_played=None, my_remaining=None) -> list:
    """记牌器：前三行各家已出牌，最后一行为对手剩余。返回行数据供画面浮层复用。"""
    rows = build_played_rows(players_played, pos_initial, initial_hand, my_played, my_remaining)

    table = Table(
        title="记牌器", title_style="bold", show_header=True,
        header_style="bold", box=None, padding=(0, 1),
    )
    table.add_column("", justify="left")
    for rank in RANKS_DESC:
        table.add_column(RANK_DISPLAY.get(rank, rank), justify="center")
    table.add_column("合计已出", justify="center", style="bold")
    table.add_column("剩余", justify="center", style="bold")

    blank = [""] * (len(RANKS_DESC) + 3)
    for row in rows:
        if row is None:
            table.add_row(*blank)
        else:
            label, values, played_total, remaining = row
            table.add_row(label, *values, played_total, remaining)

    console.print(table)
    return rows

