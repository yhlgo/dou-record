#!/usr/bin/env python
"""斗地主记牌器命令行入口。

用法示例：
    python main.py calibrate --list        # 列出可见窗口
    python main.py calibrate --title 欢乐   # 按标题定位窗口并预览 OCR
    python main.py calibrate --region 100 200 400 300   # 手动指定截图区域
    python main.py run                     # 开始连续监控记牌
    python main.py status                  # 查看当前剩余牌
    python main.py mark 3 3 小王           # 手动记录出牌
    python main.py unmark 3                # 撤销一次出牌
    python main.py reset                   # 重置整副牌
"""

from __future__ import annotations

import argparse
import sys

from card_counter.config import load_config, save_config
from card_counter.deck import Deck
from card_counter.display import render_deck
from card_counter.state import load_deck, save_deck


# ---------------------------------------------------------------- 命令实现

def cmd_status(args: argparse.Namespace, cfg: dict) -> None:
    deck = load_deck(cfg["state"]["file"])
    render_deck(deck)


def cmd_reset(args: argparse.Namespace, cfg: dict) -> None:
    deck = Deck()
    save_deck(cfg["state"]["file"], deck)
    print("已重置，54 张牌全部回到未出状态。")


def cmd_mark(args: argparse.Namespace, cfg: dict) -> None:
    deck = load_deck(cfg["state"]["file"])
    for rank in args.ranks:
        try:
            deck.mark(rank)
        except ValueError as exc:
            print(f"错误：{exc}")
            sys.exit(1)
    save_deck(cfg["state"]["file"], deck)
    render_deck(deck)


def cmd_unmark(args: argparse.Namespace, cfg: dict) -> None:
    deck = load_deck(cfg["state"]["file"])
    for rank in args.ranks:
        try:
            deck.unmark(rank)
        except ValueError as exc:
            print(f"错误：{exc}")
            sys.exit(1)
    save_deck(cfg["state"]["file"], deck)
    render_deck(deck)


def cmd_calibrate(args: argparse.Namespace, cfg: dict) -> None:
    from card_counter.capture import Capture, find_window, list_windows, window_rect

    if args.list:
        for i, (hwnd, title) in enumerate(list_windows()):
            print(f"[{i}] {title}")
        return

    # 确定截图区域
    if args.title:
        matches = find_window(args.title)
        if not matches:
            print(f"未找到标题包含「{args.title}」的窗口。可先用 --list 查看窗口列表。")
            sys.exit(1)
        hwnd, title = matches[0]
        x, y, w, h = window_rect(hwnd)
        cfg["window"]["title"] = args.title
        cfg["capture"] = {"x": x, "y": y, "width": w, "height": h}
        print(f"已定位窗口：{title}（{w}x{h}，位于 {x},{y}）")
    elif args.region:
        x, y, w, h = args.region
        cfg["capture"] = {"x": x, "y": y, "width": w, "height": h}
    elif args.full:
        cfg["window"]["title"] = ""
        cfg["capture"] = {"x": None, "y": None, "width": None, "height": None}
    else:
        # 未指定则沿用当前配置，仅做一次预览
        pass

    save_config(args.config, cfg)

    # 抓一帧并预览 OCR
    import cv2

    from card_counter.recognizer import Recognizer

    capture = Capture(cfg)
    recognizer = Recognizer(cfg)
    img = capture.grab()

    annotated, detections = recognizer.debug(img)
    cv2.imwrite("capture_preview.png", img)
    cv2.imwrite("ocr_preview.png", annotated)
    print("已保存截图：capture_preview.png、ocr_preview.png（含 OCR 标注框）")

    print("\nOCR 检测结果：")
    if not detections:
        print("  （未检测到文本）")
    for box, text, score in detections:
        flag = "✓" if score >= recognizer.threshold else "✗"
        print(f"  [{flag}] {text!r}  置信度={score:.3f}")

    ranks = recognizer.recognize(img)
    print(f"识别到的点数：{ranks if ranks else '（无）'}")
    print("\n提示：若识别不准确，可用 --region X Y W H 只框选牌桌区域后重新校准。")


def cmd_run(args: argparse.Namespace, cfg: dict) -> None:
    from card_counter.capture import Capture
    from card_counter.monitor import Monitor
    from card_counter.recognizer import Recognizer

    deck = load_deck(cfg["state"]["file"])
    capture = Capture(cfg)
    recognizer = Recognizer(cfg)

    def on_update(newly: list[str]) -> None:
        save_deck(cfg["state"]["file"], deck)
        print(f"\n[记牌] 新出：{' '.join(newly)}")
        render_deck(deck)

    monitor = Monitor(capture, recognizer, deck, cfg, on_update=on_update)

    print("开始连续监控，按 Ctrl+C 停止。当前牌局：")
    render_deck(deck)
    try:
        monitor.run()
    except KeyboardInterrupt:
        pass
    finally:
        monitor.stop()
        save_deck(cfg["state"]["file"], deck)
        print("\n已停止监控，状态已保存。")


# ---------------------------------------------------------------- 入口

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="doudizhu", description="斗地主记牌器（CLI，截图 OCR 自动记牌）"
    )
    parser.add_argument("--config", default="config.yaml", help="配置文件路径")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="查看当前剩余牌统计").set_defaults(func=cmd_status)

    sub.add_parser("reset", help="重置记牌状态").set_defaults(func=cmd_reset)

    p_mark = sub.add_parser("mark", help="手动记录出牌，如：mark 3 3 小王")
    p_mark.add_argument("ranks", nargs="+", help="要记录的点数（3~10、J、Q、K、A、2、小王、大王）")
    p_mark.set_defaults(func=cmd_mark)

    p_unmark = sub.add_parser("unmark", help="撤销出牌，如：unmark 3")
    p_unmark.add_argument("ranks", nargs="+", help="要撤销的点数")
    p_unmark.set_defaults(func=cmd_unmark)

    p_cal = sub.add_parser("calibrate", help="校准截图区域并预览 OCR")
    p_cal.add_argument("--list", action="store_true", help="列出所有可见窗口")
    p_cal.add_argument("--title", help="按标题子串定位游戏窗口")
    p_cal.add_argument(
        "--region", nargs=4, type=int, metavar=("X", "Y", "W", "H"), help="手动指定截图区域"
    )
    p_cal.add_argument("--full", action="store_true", help="使用全屏截图")
    p_cal.set_defaults(func=cmd_calibrate)

    sub.add_parser("run", help="开始连续监控记牌").set_defaults(func=cmd_run)

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    cfg = load_config(args.config)
    args.func(args, cfg)


if __name__ == "__main__":
    main()
