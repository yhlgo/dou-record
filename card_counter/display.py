"""终端输出剩余牌统计。"""

from __future__ import annotations

from rich.console import Console
from rich.table import Table
from rich.text import Text

from .deck import TOTAL_PER_RANK, all_ranks

console = Console()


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

    for rank in all_ranks():
        rem = deck.remaining(rank)
        total_for_rank = TOTAL_PER_RANK[rank]
        bar = "█" * rem + "░" * (total_for_rank - rem)
        bar_text = Text(bar, style="green" if rem else "dim")
        played_text = Text(
            str(deck.played[rank]),
            style="red" if deck.played[rank] else "dim",
        )
        table.add_row(rank, bar_text, played_text)

    console.print(table)

    gone = deck.gone_ranks()
    if gone:
        console.print("[dim]已出完的点数：[/dim]" + " ".join(gone))
    console.print()
