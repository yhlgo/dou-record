#!/usr/bin/env python
"""斗地主记牌器命令行入口。

用法示例：
    python main.py template                # 采集牌面模板（GUI 框选）
    python main.py pick                    # 框选 4 个识别区域（手牌/左出牌/右出牌/底牌）
    python main.py calibrate --list        # 列出可见窗口
    python main.py calibrate --title 欢乐   # 按标题定位窗口并预览匹配结果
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
from card_counter.deck import Deck, all_ranks, sort_ranks_desc
from card_counter.display import render_deck
from card_counter.state import load_deck, save_deck, save_state


# ---------------------------------------------------------------- 命令实现

def cmd_status(args: argparse.Namespace, cfg: dict) -> None:
    deck = load_deck(cfg["state"]["file"])
    render_deck(deck)


def cmd_reset(args: argparse.Namespace, cfg: dict) -> None:
    deck = Deck()
    save_state(cfg["state"]["file"], deck, {}, {"dizhu": None, "in_game": False, "history": []})
    print("已重置：牌堆、地主、对局状态全部清零。")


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


def cmd_pick(args: argparse.Namespace, cfg: dict) -> None:
    from card_counter.capture import Capture
    from card_counter.regions import pick_regions

    capture = Capture(cfg)
    img = capture.grab()
    print("请在弹出的窗口中依次框选 4 个牌区、2 个剩余张数区和记牌器浮层位置：")
    picked = pick_regions(img, cfg.get("regions", {}))
    overlay_rect = picked.pop("overlay", None)
    cfg["regions"] = picked
    if overlay_rect:
        cfg.setdefault("overlay", {}).update(overlay_rect)
    save_config(args.config, cfg)
    print("已更新 config.yaml 的 regions 段" + ("与 overlay 段。" if overlay_rect else "。"))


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

    # 抓一帧并用模板匹配预览
    import cv2

    from card_counter.matcher import Matcher

    capture = Capture(cfg)
    img = capture.grab()
    cv2.imwrite("capture_preview.png", img)
    print("已保存截图：capture_preview.png")

    matcher = Matcher(cfg)
    missing = matcher.missing_templates()
    if missing:
        print(f"缺失模板：{' '.join(missing)}")
        print("请先运行：python main.py template 采集模板")
        return

    from card_counter.regions import (
        CARD_REGIONS,
        DIZHU_REGIONS,
        REGION_DEFS,
        crop_region,
        region_rect,
    )

    from collections import Counter

    from card_counter.state import load_state, save_state

    deck, players_played, meta = load_state(cfg["state"]["file"])
    my_hand_ranks: list[str] = []
    bottom_ranks: list[str] = []

    annotated = img.copy()
    print(f"\n模板匹配结果（阈值 {matcher.threshold}）：")
    found_any = False
    for key, label in CARD_REGIONS:
        frac = cfg["regions"].get(key)
        if not frac:
            continue
        if key == "bottom" and meta.get("bottom_cards"):
            bottom_ranks = list(meta["bottom_cards"])
            continue  # 底牌区已记录，不再做模板匹配
        sub, ox, oy = crop_region(img, frac)
        detections = matcher.detect(sub)
        detections = sorted(detections, key=lambda d: d[2])  # 按 x 坐标从左到右
        ranks = [r for r, *_ in detections]
        if key == "my_hand":
            ranks = sort_ranks_desc(ranks)
            my_hand_ranks = ranks
        if key == "bottom":
            bottom_ranks = list(ranks)
        if key in ("plays_left", "plays_right"):
            # 累计该出牌区已出的牌（取历史最大，避免重复计数）
            acc = players_played.setdefault(key, {})
            for rk, c in Counter(ranks).items():
                acc[rk] = max(acc.get(rk, 0), c)
        found_any = found_any or bool(detections)
        if key != "bottom":
            print(f"  [{label}] {ranks if ranks else '（无）'}")
        for rank, score, dx, dy, tw, th in detections:
            cv2.rectangle(
                annotated, (ox + dx, oy + dy), (ox + dx + tw, oy + dy + th),
                (0, 255, 0), 2,
            )
            cv2.putText(
                annotated, f"{rank} {score:.2f}", (ox + dx, max(oy + dy - 6, 12)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2,
            )

    # 地主：确定后保存状态，不每帧重判
    saved_dizhu = meta.get("dizhu")
    if saved_dizhu:
        print(f"\n地主（已保存）：{saved_dizhu}")
        pos_initial = {
            "dizhu_left": 20 if saved_dizhu == "left" else 17,
            "dizhu_right": 20 if saved_dizhu == "right" else 17,
        }
    else:
        print("\n地主未确定，尝试识别（需开局剩余 17/20）：")
        pos_initial = {}
        has_num_tmpl = "20" in matcher.templates or "17" in matcher.templates
        if not has_num_tmpl:
            print("  （未采集 17/20 数字模板，跳过；可运行 python main.py template 补采）")
        else:
            for key, label in DIZHU_REGIONS:
                frac = cfg["regions"].get(key)
                if not frac:
                    continue
                sub, ox, oy = crop_region(img, frac)
                n = matcher.read_initial_count(sub)
                if n is not None:
                    pos_initial[key] = n
                    role = "地主" if n == 20 else "农民"
                    print(f"  {label}：{n} 张（{role}）")
                    x, y, rw, rh = region_rect(img, frac)
                    cv2.rectangle(annotated, (x, y), (x + rw, y + rh), (0, 0, 255), 2)
                    cv2.putText(annotated, f"{n}", (x + 2, max(y + 16, 16)),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
                else:
                    print(f"  {label}：未识别到 17/20")
        my_count = len(my_hand_ranks)
        if my_count:
            my_role = "地主" if my_count >= 20 else "农民"
            print(f"  我：{my_count} 张（{my_role}，手牌区识别）")
        # 综合判定地主并保存（确定后不再重判）
        if pos_initial.get("dizhu_left") == 20:
            meta["dizhu"] = "left"
        elif pos_initial.get("dizhu_right") == 20:
            meta["dizhu"] = "right"
        elif my_count >= 20:
            meta["dizhu"] = "self"
        if meta["dizhu"]:
            print(f"  → 地主已确定并保存：{meta['dizhu']}")

    # 地主确定时记录底牌 3 张，并按地主已出判断是否打出
    if meta.get("dizhu") and not meta.get("bottom_cards"):
        if bottom_ranks:
            meta["bottom_cards"] = list(bottom_ranks)
            meta["bottom_played"] = [False] * len(bottom_ranks)
    if meta.get("dizhu") and meta.get("bottom_cards"):
        if meta["dizhu"] in ("left", "right"):
            bpool = Counter(players_played.get("plays_" + meta["dizhu"], {}))
        else:
            bpool = Counter(meta.get("my_initial") or my_hand_ranks) - Counter(my_hand_ranks)
        bflags = []
        for rk in meta["bottom_cards"]:
            if bpool.get(rk, 0) > 0:
                bflags.append(True)
                bpool[rk] -= 1
            else:
                bflags.append(False)
        meta["bottom_played"] = bflags

    # 出牌区有任何变化 → 记录为对局中
    has_play = bool(players_played.get("plays_left")) or bool(players_played.get("plays_right"))
    if has_play and not meta.get("in_game"):
        meta["in_game"] = True
        print("\n检测到出牌，标记为对局中")

    for key, label in REGION_DEFS:
        frac = cfg["regions"].get(key)
        if frac:
            x, y, rw, rh = region_rect(img, frac)
            cv2.rectangle(annotated, (x, y), (x + rw, y + rh), (0, 200, 255), 1)

    if meta.get("dizhu") and not meta.get("my_initial") and my_hand_ranks:
        meta["my_initial"] = list(my_hand_ranks)
    base_hand = meta.get("my_initial") or my_hand_ranks

    my_played: Counter = Counter()
    if meta.get("my_initial"):
        init_c = Counter(meta["my_initial"])
        cur_c = Counter(my_hand_ranks)
        for rank in init_c:
            diff = init_c[rank] - cur_c.get(rank, 0)
            if diff > 0:
                my_played[rank] = diff

    from card_counter.display import RANK_DISPLAY, console, render_players_played

    if meta.get("bottom_cards"):
        bc_disp = []
        for rk, fl in zip(meta["bottom_cards"], meta.get("bottom_played") or []):
            d = RANK_DISPLAY.get(rk, rk)
            bc_disp.append(f"[strike]{d}[/strike]" if fl else d)
        console.print("底牌：" + " ".join(bc_disp))

    print()
    render_players_played(
        players_played, pos_initial, base_hand, my_played, len(my_hand_ranks)
    )

    save_state(cfg["state"]["file"], deck, players_played, meta)

    cv2.imwrite("match_preview.png", annotated)
    if found_any:
        print("已保存匹配标注图：match_preview.png")


def cmd_template(args: argparse.Namespace, cfg: dict) -> None:
    from card_counter.capture import Capture
    from card_counter.collector import collect_templates

    capture = Capture(cfg)
    img = capture.grab()
    out_dir = cfg["matcher"]["templates_dir"]
    print("请在弹出的窗口中依次框选各点数牌面：")
    count = collect_templates(img, out_dir)
    print(f"\n已采集 {count} 个模板，保存到 {out_dir}/")


def cmd_run(args: argparse.Namespace, cfg: dict) -> None:
    import os
    import time
    from collections import Counter

    import cv2

    from card_counter.capture import Capture, FrameGrabber
    from card_counter.display import (
        RANK_DISPLAY,
        console,
        others_remaining_dict,
        render_players_played,
    )
    from card_counter.matcher import Matcher
    from card_counter.regions import CARD_REGIONS, DIZHU_REGIONS, crop_region
    from card_counter.state import load_state

    deck, players_played, meta = load_state(cfg["state"]["file"])
    capture = Capture(cfg)
    grabber = FrameGrabber(capture, interval=0.1)
    grabber.start()
    matcher = Matcher(cfg)
    interval = float(cfg["monitor"]["interval"])

    overlay = None
    if cfg.get("overlay", {}).get("enabled"):
        from card_counter.overlay import Overlay

        overlay = Overlay(cfg, args.config)

    def clear() -> None:
        os.system("cls" if os.name == "nt" else "clear")

    def snapshot_of(zone_ranks, my_hand_ranks, pos_initial):
        return (
            tuple(my_hand_ranks),
            tuple(zone_ranks.get("plays_left", [])),
            tuple(zone_ranks.get("plays_right", [])),
            tuple(zone_ranks.get("bottom", [])),
            meta.get("dizhu"),
            tuple(sorted(pos_initial.items())),
            tuple(
                tuple(sorted((players_played.get(k) or {}).items()))
                for k in ("plays_left", "plays_right")
            ),
        )

    def img_changed(a, b, thresh: float = 6.0) -> bool:
        if a is None or b is None or a.shape != b.shape:
            return True
        return float(cv2.absdiff(a, b).mean()) > thresh

    print("开始连续监控，按 Ctrl+C 停止。")
    last_snapshot = None
    last_record = None
    prev_zones: dict[str, Counter] = {}
    cleared: dict[str, bool] = {}
    last_crop: dict = {}
    last_ranks: dict = {}
    last_dizhu: dict = {}
    prev_my_hand = None
    zone_bomb: dict[str, bool] = {}
    skip_frames_left = 0
    skip_frames_total = 0
    skip_announced = False
    bomb_skip_seconds = 1.0
    try:
        while True:
            if overlay:
                overlay.pump()
            # 炸弹动画期间出牌区会反复重绘：跳过这 1 秒的帧，抓图线程照常采集，只是不识别
            if skip_frames_left > 0:
                if not skip_announced:
                    print(f"检测到炸弹，跳过 1 秒的帧（{skip_frames_total} 帧）…")
                    skip_announced = True
                img = grabber.latest()  # 取到最新帧后直接丢弃
                skip_frames_left -= 1
                time.sleep(interval)
                continue
            img = grabber.latest()
            if img is None:
                time.sleep(0.05)
                continue
            zone_ranks: dict[str, list[str]] = {}
            my_hand_ranks: list[str] = []
            for key, label in CARD_REGIONS:
                if key == "bottom":
                    continue  # 底牌区只在确定地主时单独识别一次
                frac = cfg["regions"].get(key)
                if not frac:
                    continue
                sub, ox, oy = crop_region(img, frac)
                # 对局中：手牌区没变化才沿用上次；开局不预筛，确保识别
                if meta.get("in_game") and key == "my_hand" and not img_changed(last_crop.get(key), sub):
                    ranks = last_ranks.get(key, [])
                else:
                    detections = matcher.detect(sub)
                    detections = sorted(detections, key=lambda d: d[2])
                    ranks = [r for r, *_ in detections]
                    if key == "my_hand":
                        last_crop[key] = sub.copy()
                        last_ranks[key] = ranks
                if key == "my_hand":
                    ranks = sort_ranks_desc(ranks)
                    my_hand_ranks = ranks
                if key in ("plays_left", "plays_right"):
                    cur = Counter(ranks)
                    if not cur:
                        # 出牌区清空 → 下一手将重新累计
                        cleared[key] = True
                        prev_zones[key] = Counter()
                    else:
                        acc = players_played.setdefault(key, {})
                        if cleared.get(key):
                            # 新手：整手累加
                            for rk, c in cur.items():
                                acc[rk] = acc.get(rk, 0) + c
                            cleared[key] = False
                        else:
                            # 同一手内：只累加相对上一帧新增的
                            for rk, c in (cur - prev_zones.get(key, Counter())).items():
                                acc[rk] = acc.get(rk, 0) + c
                        prev_zones[key] = cur
                zone_ranks[key] = ranks

            # 炸弹检测：出牌区新出现 4 张同点数/王炸，或我手牌一下少 4 张同点数/大小王
            bomb = False
            for zkey in ("plays_left", "plays_right"):
                zc = Counter(zone_ranks.get(zkey, []))
                now_bomb = any(v >= 4 for v in zc.values()) or (
                    zc.get("小王", 0) > 0 and zc.get("大王", 0) > 0
                )
                if now_bomb and not zone_bomb.get(zkey):
                    bomb = True
                zone_bomb[zkey] = now_bomb
            if prev_my_hand is not None:
                gone = prev_my_hand - Counter(my_hand_ranks)
                if any(v >= 4 for v in gone.values()):
                    bomb = True
                if gone.get("小王", 0) + gone.get("大王", 0) >= 2:
                    bomb = True
            prev_my_hand = Counter(my_hand_ranks)
            if bomb:
                skip_frames_total = max(1, round(bomb_skip_seconds / interval))
                skip_frames_left = skip_frames_total
                skip_announced = False

            # 所有牌区均为空 → 视作换局/结束，自动重置
            if all(not zone_ranks.get(key) for key, _ in CARD_REGIONS):
                from card_counter.deck import Deck

                deck = Deck()
                players_played = {}
                meta = {"dizhu": None, "in_game": False, "history": [], "my_initial": None, "bottom_cards": None, "bottom_played": []}
                save_state(cfg["state"]["file"], deck, players_played, meta)
                last_snapshot = None
                last_record = None
                prev_zones = {}
                cleared = {}
                last_crop = {}
                last_ranks = {}
                last_dizhu = {}
                prev_my_hand = None
                zone_bomb = {}
                skip_frames_left = 0
                clear()
                print("（牌区均为空，已自动重置，等待新一局）")
                time.sleep(interval)
                continue

            saved_dizhu = meta.get("dizhu")
            if saved_dizhu:
                pos_initial = {
                    "dizhu_left": 20 if saved_dizhu == "left" else 17,
                    "dizhu_right": 20 if saved_dizhu == "right" else 17,
                }
            else:
                pos_initial = {}
                if "20" in matcher.templates or "17" in matcher.templates:
                    for key, label in DIZHU_REGIONS:
                        frac = cfg["regions"].get(key)
                        if not frac:
                            continue
                        sub, ox, oy = crop_region(img, frac)
                        # 对局中地主区没变化才沿用上次；开局不预筛
                        if (not meta.get("in_game")) or img_changed(last_crop.get(key), sub):
                            n = matcher.read_initial_count(sub)
                            last_crop[key] = sub.copy()
                            last_dizhu[key] = n
                        else:
                            n = last_dizhu.get(key)
                        if n is not None:
                            pos_initial[key] = n
                my_count = len(my_hand_ranks)
                if pos_initial.get("dizhu_left") == 20:
                    meta["dizhu"] = "left"
                elif pos_initial.get("dizhu_right") == 20:
                    meta["dizhu"] = "right"
                elif my_count >= 20:
                    meta["dizhu"] = "self"

            if players_played.get("plays_left") or players_played.get("plays_right"):
                meta["in_game"] = True

            # 地主确定时单独识别一次底牌区（之后不再每帧识别底牌区）
            if meta.get("dizhu") and not meta.get("bottom_cards"):
                bfrac = cfg["regions"].get("bottom")
                if bfrac:
                    sub_b, _, _ = crop_region(img, bfrac)
                    bc = [r for r, *_ in sorted(matcher.detect(sub_b), key=lambda d: d[2])]
                    if bc:
                        meta["bottom_cards"] = bc
                        meta["bottom_played"] = [False] * len(bc)

            # 底牌已打判断：地主已出里逐点数扣除，标记底牌是否打出
            if meta.get("dizhu") and meta.get("bottom_cards"):
                if meta["dizhu"] in ("left", "right"):
                    pool = Counter(players_played.get("plays_" + meta["dizhu"], {}))
                else:
                    init_c = Counter(meta.get("my_initial") or my_hand_ranks)
                    pool = init_c - Counter(my_hand_ranks)
                flags = []
                for rk in meta["bottom_cards"]:
                    if pool.get(rk, 0) > 0:
                        flags.append(True)
                        pool[rk] -= 1
                    else:
                        flags.append(False)
                meta["bottom_played"] = flags

            snapshot = snapshot_of(zone_ranks, my_hand_ranks, pos_initial)
            if snapshot == last_snapshot:
                time.sleep(interval)
                continue
            last_snapshot = snapshot

            if meta.get("dizhu") and not meta.get("my_initial") and my_hand_ranks:
                meta["my_initial"] = list(my_hand_ranks)
            base_hand = meta.get("my_initial") or my_hand_ranks

            # 从识别到地主开始记录；内容（手牌+对手剩余）与上一条完全相同则不重复记
            if meta.get("dizhu"):
                record = {
                    "my_hand": list(my_hand_ranks),
                    "others": others_remaining_dict(base_hand, players_played),
                }
                if record != last_record:
                    last_record = record
                    meta["history"].append(record)
            save_state(cfg["state"]["file"], deck, players_played, meta)

            clear()
            print("========== 实时识别（Ctrl+C 停止）==========")
            print(f"\n模板匹配结果（阈值 {matcher.threshold}）：")
            for key, label in CARD_REGIONS:
                if key == "bottom":
                    continue
                ranks = zone_ranks.get(key, [])
                print(f"  [{label}] {ranks if ranks else '（无）'}")
            if meta.get("bottom_cards"):
                bc_disp = []
                for rk, fl in zip(meta["bottom_cards"], meta.get("bottom_played") or []):
                    d = RANK_DISPLAY.get(rk, rk)
                    bc_disp.append(f"[strike] {d} [/strike]" if fl else d)
                console.print("  [底牌区] " + " ".join(bc_disp))

            if saved_dizhu:
                print(f"\n地主（已保存）：{saved_dizhu}")
            elif meta.get("dizhu"):
                print(f"\n地主（已确定）：{meta['dizhu']}")
            else:
                print("\n地主未确定，尝试识别（需开局剩余 17/20）：")
                for key, label in DIZHU_REGIONS:
                    n = pos_initial.get(key)
                    if n is not None:
                        role = "地主" if n == 20 else "农民"
                        print(f"  {label}：{n} 张（{role}）")
                    else:
                        print(f"  {label}：未识别到 17/20")
                if my_hand_ranks:
                    print(f"  我：{len(my_hand_ranks)} 张（手牌区识别）")

            my_played: Counter = Counter()
            if meta.get("my_initial"):
                init_c = Counter(meta["my_initial"])
                cur_c = Counter(my_hand_ranks)
                for rank in init_c:
                    diff = init_c[rank] - cur_c.get(rank, 0)
                    if diff > 0:
                        my_played[rank] = diff
            print()
            rows = render_players_played(
                players_played, pos_initial, base_hand, my_played, len(my_hand_ranks)
            )
            if overlay:
                overlay.update(rows)

            time.sleep(interval)
    except KeyboardInterrupt:
        pass
    finally:
        grabber.stop()
        if overlay:
            overlay.close()
        save_state(cfg["state"]["file"], deck, players_played, meta)
        print("\n已停止监控，状态已保存。")


# ---------------------------------------------------------------- 入口

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="doudizhu", description="斗地主记牌器（CLI，截图模板匹配自动记牌）"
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

    p_cal = sub.add_parser("calibrate", help="校准截图区域并预览匹配结果")
    p_cal.add_argument("--list", action="store_true", help="列出所有可见窗口")
    p_cal.add_argument("--title", help="按标题子串定位游戏窗口")
    p_cal.add_argument(
        "--region", nargs=4, type=int, metavar=("X", "Y", "W", "H"), help="手动指定截图区域"
    )
    p_cal.add_argument("--full", action="store_true", help="使用全屏截图")
    p_cal.set_defaults(func=cmd_calibrate)

    sub.add_parser("pick", help="框选 4 个识别区域").set_defaults(func=cmd_pick)

    sub.add_parser("template", help="采集牌面模板（GUI 框选）").set_defaults(func=cmd_template)

    sub.add_parser("run", help="开始连续监控记牌").set_defaults(func=cmd_run)

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    cfg = load_config(args.config)
    args.func(args, cfg)


if __name__ == "__main__":
    main()
