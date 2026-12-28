import flet as ft
import chess
import threading
import random
import uuid
import time
import json
import ssl
import math
import urllib.request
import paho.mqtt.client as mqtt
from bot import get_best_bot_move, classify_move, format_eval_text, get_bot_phrase
from mobile_graphics import THEMES, THEME_NAMES, get_piece_svg_b64

BROKER = "broker.emqx.io"
TIME_OPTIONS = (0, 1, 3, 5, 10)
VALS = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}
APP_VERSION = "1.2"

def piece_img(sym, size):
    return ft.Image(
        src=f"data:image/svg+xml;base64,{get_piece_svg_b64(sym)}",
        width=size, height=size, fit=ft.BoxFit.CONTAIN,
        animate_scale=ft.Animation(160, ft.AnimationCurve.EASE_OUT),
    )

def main(page: ft.Page):
    page.title = "Chess Pro"
    page.bgcolor = "#1E1C1A"
    page.theme_mode = ft.ThemeMode.DARK
    page.padding = 0
    page.window.width = 415
    page.window.height = 780
    page.horizontal_alignment = ft.CrossAxisAlignment.CENTER
    page.vertical_alignment = ft.MainAxisAlignment.CENTER

    ver_url = "https://github.com"
    apk_url = "https://github.com"

    def check_mobile_update():
        try:
            ctx = ssl._create_unverified_context()
            req = urllib.request.Request(ver_url, headers={"Accept": "application/vnd.github.v3.raw", "User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=5, context=ctx) as r:
                data = json.loads(r.read().decode("utf-8"))
            new_v = data.get("version", APP_VERSION)
            if new_v != APP_VERSION:
                dlg = ft.AlertDialog(
                    title=ft.Text(f"Доступно обновление {new_v}!"),
                    content=ft.Text("Вышла новая версия Chess Pro для Android."),
                    actions=[
                        ft.TextButton("Позже", on_click=lambda e: page.close(dlg)),
                        ft.Button("Скачать APK", bgcolor="#81B64C", color="#FFFFFF", on_click=lambda e: page.launch_url(apk_url)),
                    ],
                )
                page.open(dlg)
        except Exception:
            pass

    threading.Thread(target=check_mobile_update, daemon=True).start()

    state = {
        "board": chess.Board(),
        "mode": "BOT",
        "bot_level": 1,
        "bot_side": "WHITE",
        "time_mins": 5,
        "theme": "Chess.com",
        "active_cheats": set(),
        "player_color": chess.WHITE,
        "board_flipped": False,
        "selected_sq": None,
        "valid_moves": list(),
        "last_move": None,
        "hint_move": None,
        "promo_move": None,
        "reviews": list(),
        "review_mode": False,
        "review_step": 0,
        "eval_white": 0,
        "good_streak": 0,
        "bot_say": "",
        "room_code": str(random.randint(10000, 99999)),
        "online_role": "HOST",
        "my_id": str(uuid.uuid4())[:8],
        "mqtt": None,
        "topic": "",
        "waiting": False,
        "bot_thinking": False,
        "w_time": 300.0,
        "b_time": 300.0,
        "running": False,
    }

    grid_cells = list()
    cell_cache = {}
    def get_themes_dict():
        d = dict(THEMES)
        if "VIP" in state["active_cheats"]:
            d["Золото VIP"] = ("#FAEBAF", "#B98C2D", "#FFD700")
        return d

    err_txt = ft.Text("", color="#F55F5F", size=12, weight=ft.FontWeight.BOLD)
    cheat_status = ft.Text("", color="#91D75F", size=12)

    tab_seg = ft.SegmentedButton(
        selected={"PLAY"},
        segments=[
            ft.Segment(value="PLAY", label=ft.Text("Играть", size=12, weight=ft.FontWeight.BOLD)),
            ft.Segment(value="STYLE", label=ft.Text("Оформление", size=12, weight=ft.FontWeight.BOLD)),
            ft.Segment(value="SECRETS", label=ft.Text("Секреты", size=12, weight=ft.FontWeight.BOLD)),
        ],
    )

    mode_seg = ft.SegmentedButton(
        selected={"BOT"},
        segments=[
            ft.Segment(value="BOT", label=ft.Text("Против ИИ", size=12)),
            ft.Segment(value="ONLINE", label=ft.Text("Онлайн", size=12)),
            ft.Segment(value="LOCAL", label=ft.Text("На двоих", size=12)),
        ],
    )

    bot_seg = ft.SegmentedButton(
        selected={"1"},
        segments=[
            ft.Segment(value="0", label=ft.Text("Новичок", size=11)),
            ft.Segment(value="1", label=ft.Text("Любитель", size=11)),
            ft.Segment(value="2", label=ft.Text("Мастер", size=11)),
        ],
    )

    bot_side_seg = ft.SegmentedButton(
        selected={"WHITE"},
        segments=[
            ft.Segment(value="WHITE", label=ft.Text("Белые", size=11)),
            ft.Segment(value="RANDOM", label=ft.Text("Случайно", size=11)),
            ft.Segment(value="BLACK", label=ft.Text("Чёрные", size=11)),
        ],
    )

    bot_settings_box = ft.Column([bot_seg, bot_side_seg], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=8)

    role_seg = ft.SegmentedButton(
        selected={"HOST"},
        segments=[
            ft.Segment(value="HOST", label=ft.Text("Белые", size=11)),
            ft.Segment(value="JOIN", label=ft.Text("Чёрные", size=11)),
        ],
    )

    room_tf = ft.TextField(
        value=state["room_code"], width=95, height=40, text_size=15,
        max_length=5, keyboard_type=ft.KeyboardType.NUMBER,
        text_align=ft.TextAlign.CENTER, content_padding=4, bgcolor="#2A2825",
    )

    def gen_new_code(e):
        room_tf.value = str(random.randint(10000, 99999))
        room_tf.update()

    online_box = ft.Row(
        [role_seg, room_tf, ft.IconButton(ft.Icons.REFRESH, tooltip="Новый код", on_click=gen_new_code)],
        alignment=ft.MainAxisAlignment.CENTER, visible=False, spacing=4,
    )

    local_hint = ft.Container(
        visible=False, bgcolor="#2A2825", border_radius=10, padding=10,
        content=ft.Text("Белые и чёрные ходят по очереди на одном экране", size=12, color="#BDB9B2", text_align=ft.TextAlign.CENTER),
    )

    time_seg = ft.SegmentedButton(
        selected={"5"},
        segments=[ft.Segment(value=str(t), label=ft.Text("∞" if t == 0 else f"{t}м", size=11)) for t in TIME_OPTIONS],
    )

    theme_preview_row = ft.Row(alignment=ft.MainAxisAlignment.CENTER, spacing=0)
    theme_title_txt = ft.Text("Chess.com", size=14, weight=ft.FontWeight.BOLD, color="#FFFFFF")

    def rebuild_theme_preview():
        t_name = state["theme"]
        themes = get_themes_dict()
        if t_name not in themes:
            t_name = "Chess.com"
            state["theme"] = t_name
        l_c, d_c, _ = themes[t_name]
        theme_title_txt.value = t_name
        demo = ("K", "q", "N", "b")
        theme_preview_row.controls = [
            ft.Container(width=44, height=44, bgcolor=l_c if i % 2 == 0 else d_c, alignment=ft.Alignment(0, 0), content=piece_img(demo[i], 36))
            for i in range(4)
        ]

    def step_theme_menu(delta):
        keys = list(get_themes_dict().keys())
        state["theme"] = keys[(keys.index(state["theme"]) + delta) % len(keys)]
        rebuild_theme_preview()
        summary_txt.value = get_summary_text()
        page.update()

    def get_summary_text():
        t_val = int(next(iter(time_seg.selected)))
        t_str = "Без лимита" if t_val == 0 else f"{t_val} мин"
        return f"⏱ {t_str}   •   🎨 {state['theme']}"

    summary_txt = ft.Text(get_summary_text(), size=12, color="#B8B5AE")

    def on_time_change(e):
        summary_txt.value = get_summary_text()
        summary_txt.update()

    time_seg.on_change = on_time_change
    rebuild_theme_preview()
    cheat_tf = ft.TextField(
        hint_text="СЕКРЕТНЫЙ КОД...", width=185, height=42, text_size=13,
        text_align=ft.TextAlign.CENTER, content_padding=4, bgcolor="#2A2825",
    )

    def apply_cheat(e):
        c = cheat_tf.value.strip().upper()
        valid = {"QUEEN": "Армия ферзей!", "KNIGHT": "Армия коней!", "VIP": "Золотая доска VIP!"}
        if c in valid:
            if c in state["active_cheats"]:
                state["active_cheats"].remove(c)
                cheat_status.value = f"Код {c} отключён"
            else:
                state["active_cheats"].add(c)
                cheat_status.value = f"Активировано: {valid[c]}"
            cheat_tf.value = ""
            rebuild_theme_preview()
            summary_txt.value = get_summary_text()
        else:
            cheat_status.value = "Доступные коды: QUEEN, KNIGHT, VIP"
        page.update()

    tab_play_view = ft.Column(
        horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=10,
        controls=[
            mode_seg,
            ft.Container(bgcolor="#1C1A18", border_radius=12, padding=10, width=335, content=ft.Column([bot_settings_box, online_box, local_hint], horizontal_alignment=ft.CrossAxisAlignment.CENTER)),
            ft.Container(bgcolor="#1C1A18", border_radius=10, padding=8, width=335, alignment=ft.Alignment(0, 0), content=summary_txt),
        ],
    )

    tab_style_view = ft.Column(
        visible=False, horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=10,
        controls=[
            ft.Text("Контроль времени", size=13, color="#D5D2CC", weight=ft.FontWeight.BOLD),
            time_seg,
            ft.Text("Стиль доски (листайте стрелками)", size=13, color="#D5D2CC", weight=ft.FontWeight.BOLD),
            ft.Row(
                alignment=ft.MainAxisAlignment.CENTER, spacing=12,
                controls=[
                    ft.IconButton(ft.Icons.CHEVRON_LEFT, bgcolor="#32302D", on_click=lambda e: step_theme_menu(-1)),
                    ft.Column([theme_title_txt, ft.Container(border=ft.Border.all(2, "#3E3B37"), border_radius=8, content=theme_preview_row)], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=6),
                    ft.IconButton(ft.Icons.CHEVRON_RIGHT, bgcolor="#32302D", on_click=lambda e: step_theme_menu(1)),
                ],
            ),
        ],
    )

    tab_secrets_view = ft.Column(
        visible=False, horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=10,
        controls=[
            ft.Text("Активация бонусных кодов", size=13, color="#D5D2CC", weight=ft.FontWeight.BOLD),
            ft.Row([cheat_tf, ft.Button("Ввод", bgcolor="#4673A5", color="#FFFFFF", height=42, on_click=apply_cheat)], alignment=ft.MainAxisAlignment.CENTER),
            cheat_status,
        ],
    )

    def on_tab_change(e):
        t = next(iter(tab_seg.selected))
        tab_play_view.visible = (t == "PLAY")
        tab_style_view.visible = (t == "STYLE")
        tab_secrets_view.visible = (t == "SECRETS")
        page.update()

    def on_mode_change(e):
        m = next(iter(mode_seg.selected))
        state["mode"] = m
        bot_settings_box.visible = (m == "BOT")
        online_box.visible = (m == "ONLINE")
        local_hint.visible = (m == "LOCAL")
        page.update()

    tab_seg.on_change = on_tab_change
    mode_seg.on_change = on_mode_change

    top_badge = ft.Text("Ход #1", size=12, color="#C3C0BA", weight=ft.FontWeight.BOLD)
    top_name_txt = ft.Text("Бот", size=13, weight=ft.FontWeight.BOLD, color="#F5F5F5")
    bot_speech_txt = ft.Text("", size=11, italic=True, color="#A8D08D")
    top_cap_row = ft.Row(spacing=1)
    top_clk_txt = ft.Text("05:00", size=15, weight=ft.FontWeight.BOLD, color="#FFFFFF")
    top_clk_box = ft.Container(width=76, height=32, bgcolor="#2C2A27", border_radius=6, alignment=ft.Alignment(0, 0), content=top_clk_txt, animate=ft.Animation(200))

    bot_name_txt = ft.Text("Вы (Белые)", size=13, weight=ft.FontWeight.BOLD, color="#F5F5F5")
    bot_cap_row = ft.Row(spacing=1)
    bot_clk_txt = ft.Text("05:00", size=15, weight=ft.FontWeight.BOLD, color="#FFFFFF")
    bot_clk_box = ft.Container(width=76, height=32, bgcolor="#81B64C", border_radius=6, alignment=ft.Alignment(0, 0), content=bot_clk_txt, animate=ft.Animation(200))

    eval_fill_w = ft.Container(bgcolor="#F2F0EB", width=160, height=14, animate=ft.Animation(250, ft.AnimationCurve.EASE_OUT))
    eval_lbl_txt = ft.Text("0.0", size=10, weight=ft.FontWeight.BOLD, color="#BDB9B2")
    moves_strip = ft.Row(scroll=ft.ScrollMode.AUTO, spacing=4, height=28)

    board_col = ft.Column(spacing=0)
    overlay_box = ft.Container(visible=False, animate_scale=ft.Animation(200, ft.AnimationCurve.EASE_OUT))
    coach_box = ft.Container(visible=False, animate_opacity=ft.Animation(200))

    def close_net():
        if state["mqtt"]:
            try:
                state["mqtt"].publish(state["topic"], f"{state['my_id']}:LEAVE")
                state["mqtt"].disconnect()
            except Exception:
                pass
            state["mqtt"] = None

    def send_net(msg):
        if state["mqtt"] and state["topic"]:
            state["mqtt"].publish(state["topic"], f"{state['my_id']}:{msg}")

    def calc_acc(color):
        w = {"!!": 100, "★": 100, "✓": 88, "?!": 65, "?": 35, "??": 10}
        vals = [w[r["tag"]] for r in state["reviews"] if r["color"] == color and r["tag"] in w]
        return int(sum(vals) / len(vals)) if vals else 100

    def get_captured(b):
        start = {chess.PAWN: 8, chess.KNIGHT: 2, chess.BISHOP: 2, chess.ROOK: 2, chess.QUEEN: 1}
        w_lost, b_lost, ws, bs = list(), list(), 0, 0
        for pt, cnt in start.items():
            wc, bc = len(b.pieces(pt, chess.WHITE)), len(b.pieces(pt, chess.BLACK))
            ws += wc * VALS[pt]
            bs += bc * VALS[pt]
            w_lost.extend([chess.Piece(pt, chess.WHITE).symbol()] * max(0, cnt - wc))
            b_lost.extend([chess.Piece(pt, chess.BLACK).symbol()] * max(0, cnt - bc))
        return w_lost, b_lost, ws - bs
    def update_clocks_only():
        is_w = not state["board_flipped"]
        fmt = lambda s: "∞" if state["time_mins"] == 0 else f"{int(s)//60:02d}:{int(s)%60:02d}"
        top_clk_txt.value = fmt(state["b_time"] if is_w else state["w_time"])
        bot_clk_txt.value = fmt(state["w_time"] if is_w else state["b_time"])

    def jump_to_move(idx):
        if 0 <= idx < len(state["reviews"]):
            state["review_step"] = idx
            state["review_mode"] = (idx < len(state["reviews"]) - 1) or state["board"].is_game_over()
            overlay_box.visible = False
            refresh_board_fast()
            page.update()

    def update_moves_strip():
        pills = list()
        for idx, rev in enumerate(state["reviews"]):
            is_sel = (idx == state["review_step"]) and (state["review_mode"] or idx == len(state["reviews"]) - 1)
            prefix = f"{rev['num']}." if rev["color"] == chess.WHITE else ""
            lbl = f"{prefix}{rev['san']}"
            pills.append(
                ft.Container(
                    bgcolor="#4A4741" if is_sel else "#2C2A27",
                    border=ft.Border.all(1.5, rev["col"]) if is_sel else None,
                    border_radius=6, padding=ft.Padding.symmetric(horizontal=7, vertical=3),
                    on_click=lambda e, i=idx: jump_to_move(i),
                    content=ft.Row(
                        spacing=3,
                        controls=[
                            ft.Text(lbl, size=11, color="#FFFFFF", weight=ft.FontWeight.BOLD if is_sel else ft.FontWeight.NORMAL),
                            ft.Text(rev["tag"], size=10, color=rev["col"], weight=ft.FontWeight.BOLD) if rev["tag"] != "..." else ft.Container(),
                        ],
                    ),
                )
            )
        moves_strip.controls = pills

    def update_bars():
        active_rev = state["reviews"][state["review_step"]] if (state["review_mode"] and state["reviews"]) else (state["reviews"][-1] if state["reviews"] else None)
        b = chess.Board(active_rev["fen"]) if (state["review_mode"] and active_rev) else state["board"]
        is_w = not state["board_flipped"]
        w_lost, b_lost, diff = get_captured(b)

        ev = active_rev["eval_white"] if active_rev else 0
        clamped = max(-900, min(900, ev))
        ratio = max(0.06, min(0.94, 1.0 / (1.0 + math.exp(-clamped / 260.0))))
        eval_fill_w.width = int(320 * ratio)
        eval_lbl_txt.value = format_eval_text(ev)

        top_cap = w_lost if is_w else b_lost
        bot_cap = b_lost if is_w else w_lost
        top_adv = -diff if is_w else diff
        bot_adv = diff if is_w else -diff

        top_cap_row.controls = [piece_img(s, 14) for s in top_cap[:12]] + ([ft.Text(f"+{top_adv}", size=11, color="#B4B2AC")] if top_adv > 0 else list())
        bot_cap_row.controls = [piece_img(s, 14) for s in bot_cap[:12]] + ([ft.Text(f"+{bot_adv}", size=11, color="#B4B2AC")] if bot_adv > 0 else list())
        update_clocks_only()

        top_color = chess.BLACK if is_w else chess.WHITE
        bot_color = chess.WHITE if is_w else chess.BLACK
        top_turn = (b.turn == top_color) and not state["review_mode"] and not state["waiting"]
        bot_turn = (b.turn == bot_color) and not state["review_mode"] and not state["waiting"]
        top_clk_box.bgcolor = "#81B64C" if top_turn else "#2C2A27"
        bot_clk_box.bgcolor = "#81B64C" if bot_turn else "#2C2A27"

        if state["mode"] == "BOT":
            levels = ("Новичок", "Любитель", "Мастер")
            base_b = f"Бот ({levels[state['bot_level']]})"
            top_name_txt.value = f"{base_b} • думает..." if state["bot_thinking"] else base_b
            bot_speech_txt.value = f"💬 «{state['bot_say']}»" if state["bot_say"] else ""
        else:
            bot_speech_txt.value = ""

        if state["waiting"]:
            top_badge.value = f"Комната #{state['room_code']}..."
        elif state["review_mode"]:
            top_badge.value = f"Обзор {state['review_step']+1}/{len(state['reviews'])}"
        else:
            top_badge.value = f"Ход #{b.fullmove_number}"
        update_moves_strip()

    def show_end_card(title, sub, is_mate):
        w_acc, b_acc = calc_acc(chess.WHITE), calc_acc(chess.BLACK)
        tags = (("!!", "Блестяще"), ("★", "Лучший"), ("✓", "Хорошо"), ("?!", "Неточн."), ("?", "Ошибка"), ("??", "Зевок"))
        stats_rows = list()
        for i in range(0, 6, 2):
            t1, l1 = tags[i]
            t2, l2 = tags[i + 1]
            c1 = sum(1 for r in state["reviews"] if r["tag"] == t1)
            c2 = sum(1 for r in state["reviews"] if r["tag"] == t2)
            stats_rows.append(
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_AROUND,
                    controls=[
                        ft.Text(f"{t1} {l1}: {c1}", size=12, color="#E6E6E6"),
                        ft.Text(f"{t2} {l2}: {c2}", size=12, color="#E6E6E6"),
                    ],
                )
            )

        btns = [ft.Button("Разбор с тренером", bgcolor="#2D7DA5", color="#FFFFFF", on_click=start_review)]
        if state["mode"] != "ONLINE":
            btns.append(ft.Button("Ещё раз", bgcolor="#81B64C", color="#FFFFFF", on_click=start_game))

        overlay_box.visible = True
        overlay_box.content = ft.Container(
            bgcolor="#24221F", border=ft.Border.all(2, "#EB4141" if is_mate else "#81B64C"),
            border_radius=14, padding=14, width=320,
            content=ft.Column(
                horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=8,
                controls=[
                    ft.Text(title, size=28, weight=ft.FontWeight.BOLD, color="#FF5555" if is_mate else "#FFDC50"),
                    ft.Text(sub, size=15, color="#F5F5F5", weight=ft.FontWeight.BOLD),
                    ft.Text(f"Точность: Белые {w_acc}% | Чёрные {b_acc}%", size=12, color="#B4E182"),
                    *stats_rows,
                    ft.Row(btns, alignment=ft.MainAxisAlignment.CENTER, spacing=8),
                ],
            ),
        )
    def start_review(e):
        if not state["reviews"]:
            return
        state["review_mode"] = True
        state["review_step"] = 0
        overlay_box.visible = False
        refresh_board_fast()
        page.update()

    def step_review(delta):
        nxt = state["review_step"] + delta
        if 0 <= nxt < len(state["reviews"]):
            state["review_step"] = nxt
            state["review_mode"] = (nxt < len(state["reviews"]) - 1) or state["board"].is_game_over()
            refresh_board_fast()
            page.update()

    def compute_human_delay(board_before, move, elapsed_calc):
        num_moves = board_before.legal_moves.count()
        is_cap = board_before.is_capture(move)
        gives_chk = board_before.gives_check(move)
        move_num = board_before.fullmove_number

        if num_moves <= 2:
            target = random.uniform(0.45, 0.85)
        elif move_num <= 3:
            target = random.uniform(0.75, 1.35)
        elif is_cap and not gives_chk:
            target = random.uniform(0.85, 1.55)
        elif gives_chk or board_before.is_check():
            target = random.uniform(1.45, 2.65)
        else:
            target = random.uniform(1.25, 2.85)
        if 8 <= move_num <= 28 and random.random() < 0.25:
            target += random.uniform(0.8, 1.4)
        return max(0.25, target - elapsed_calc)

    def execute_move(move, from_net=False):
        b_before = state["board"].copy()
        mover = state["board"].turn
        san_str = b_before.san(move)
        m_num = b_before.fullmove_number
        is_bot_move = (state["mode"] == "BOT" and mover != state["player_color"])
        was_cap = b_before.is_capture(move)

        state["board"].push(move)
        state["last_move"] = move
        state["hint_move"] = None
        state["selected_sq"] = None
        state["valid_moves"] = list()
        state["review_mode"] = False

        if is_bot_move:
            if state["board"].is_check():
                state["bot_say"] = get_bot_phrase("bot_check")
            elif was_cap:
                state["bot_say"] = get_bot_phrase("bot_capture")
            else:
                bot_sign = 1 if mover == chess.WHITE else -1
                ev_for_bot = state["eval_white"] * bot_sign
                if ev_for_bot >= 220 and random.random() < 0.55:
                    state["bot_say"] = get_bot_phrase("bot_winning")
                elif ev_for_bot <= -220 and random.random() < 0.55:
                    state["bot_say"] = get_bot_phrase("bot_losing")
                elif random.random() < 0.45:
                    state["bot_say"] = get_bot_phrase("normal")

        entry = {"move": move, "san": san_str, "num": m_num, "color": mover, "fen": state["board"].fen(), "tag": "...", "name": "Оценка...", "col": "#787878", "eval_white": state["eval_white"], "comment": "Тренер анализирует ход..."}
        state["reviews"].append(entry)
        state["review_step"] = len(state["reviews"]) - 1

        if not from_net and state["mode"] == "ONLINE":
            send_net(move.uci())

        b = state["board"]
        if b.is_checkmate():
            state["running"] = False
            win = "Чёрные победили!" if b.turn == chess.WHITE else "Белые победили!"
            show_end_card("МАТ!", win, True)
        elif b.is_stalemate():
            state["running"] = False
            show_end_card("ПАТ!", "Ничья", False)

        refresh_board_fast()
        page.update()

        def worker_eval():
            res = classify_move(b_before, move)
            r, g, bl = res["color"]
            comment = res["comment"]

            if not is_bot_move:
                if res["tag"] in ("!!", "★", "✓"):
                    state["good_streak"] += 1
                    if state["good_streak"] >= 3:
                        comment += f" 🔥 Серия: {state['good_streak']} точных хода подряд!"
                    if state["mode"] == "BOT" and res["tag"] in ("!!", "★") and random.random() < 0.5:
                        state["bot_say"] = get_bot_phrase("player_good")
                else:
                    state["good_streak"] = 0
                    if state["mode"] == "BOT" and res["tag"] in ("?", "??") and random.random() < 0.7:
                        state["bot_say"] = get_bot_phrase("player_blunder")

            entry.update({"tag": res["tag"], "name": res["name"], "col": f"#{r:02x}{g:02x}{bl:02x}", "eval_white": res["eval_white"], "comment": comment})
            state["eval_white"] = res["eval_white"]
            if state["running"] or state["review_mode"]:
                refresh_board_fast()
                page.update()

        threading.Thread(target=worker_eval, daemon=True).start()

        if state["mode"] == "BOT" and b.turn != state["player_color"] and not b.is_game_over():
            state["bot_thinking"] = True
            update_bars()
            page.update()
            def bot_job():
                t0 = time.time()
                b_copy = b.copy()
                bm = get_best_bot_move(b_copy, state["bot_level"])
                elapsed = time.time() - t0
                if bm:
                    time.sleep(compute_human_delay(b_copy, bm, elapsed))
                state["bot_thinking"] = False
                if bm and state["running"]:
                    execute_move(bm, from_net=True)
            threading.Thread(target=bot_job, daemon=True).start()

    def choose_promo(pt):
        if state["promo_move"]:
            m = chess.Move(state["promo_move"].from_square, state["promo_move"].to_square, promotion=pt)
            state["promo_move"] = None
            overlay_box.visible = False
            execute_move(m)

    def on_sq_click(sq):
        b = state["board"]
        if state["waiting"] or state["bot_thinking"] or b.is_game_over() or state["review_mode"] or state["promo_move"]:
            return
        if state["mode"] in ("ONLINE", "BOT") and b.turn != state["player_color"]:
            return

        for m in state["valid_moves"]:
            if m.to_square == sq:
                if m.promotion:
                    state["promo_move"] = m
                    syms = ('Q', 'R', 'B', 'N') if b.turn == chess.WHITE else ('q', 'r', 'b', 'n')
                    pts = (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT)
                    overlay_box.visible = True
                    overlay_box.content = ft.Container(
                        bgcolor="#201E1C", border=ft.Border.all(2, "#81B64C"), border_radius=12, padding=10,
                        content=ft.Row(
                            alignment=ft.MainAxisAlignment.CENTER,
                            controls=[ft.Container(content=piece_img(s, 48), on_click=lambda e, p=pt: choose_promo(p)) for s, pt in zip(syms, pts)],
                        ),
                    )
                    page.update()
                else:
                    execute_move(m)
                return

        p = b.piece_at(sq)
        if p and p.color == b.turn:
            state["selected_sq"] = sq
            state["valid_moves"] = [m for m in b.legal_moves if m.from_square == sq and (m.promotion is None or m.promotion == chess.QUEEN)]
        else:
            state["selected_sq"] = None
            state["valid_moves"] = list()
        refresh_board_fast()
        page.update()

    def build_board_grid():
        grid_cells.clear()
        cell_cache.clear()
        w_avail = (page.width if page.width else 415) - 20
        sq_sz = max(38, min(52, w_avail // 8))
        rows = list()
        for idx in range(64):
            stack = ft.Stack(list())
            cell = ft.Container(
                width=sq_sz, height=sq_sz, content=stack,
                animate=ft.Animation(150, ft.AnimationCurve.EASE_OUT),
            )
            grid_cells.append((cell, stack, sq_sz))
            if len(grid_cells) % 8 == 0:
                row_items = [grid_cells[j][0] for j in range(len(grid_cells) - 8, len(grid_cells))]
                rows.append(ft.Row(row_items, spacing=0, alignment=ft.MainAxisAlignment.CENTER))
        board_col.controls = rows

    def refresh_board_fast():
        if not grid_cells:
            build_board_grid()
        update_bars()
        active_rev = state["reviews"][state["review_step"]] if (state["review_mode"] and state["reviews"]) else (state["reviews"][-1] if state["reviews"] else None)
        b = chess.Board(active_rev["fen"]) if (state["review_mode"] and active_rev) else state["board"]
        disp_move = active_rev["move"] if (state["review_mode"] and active_rev) else state["last_move"]

        themes = get_themes_dict()
        light_c, dark_c, high_c = themes[state["theme"]]
        is_w = not state["board_flipped"]
        valid_targets = {m.to_square: b.is_castling(m) for m in state["valid_moves"]} if not state["review_mode"] else {}
        last_sqs = {disp_move.from_square, disp_move.to_square} if disp_move else set()
        hint_sqs = {state["hint_move"].from_square, state["hint_move"].to_square} if (state["hint_move"] and not state["review_mode"]) else set()
        king_sq = b.king(b.turn) if b.is_check() else None
        is_mate = b.is_checkmate()
        files, ranks = ("abcdefgh" if is_w else "hgfedcba"), ("87654321" if is_w else "12345678")

        for idx in range(64):
            r_idx, c_idx = idx // 8, idx % 8
            r, c = (r_idx if is_w else 7 - r_idx), (c_idx if is_w else 7 - c_idx)
            sq = chess.square(c, 7 - r)
            cell, stack, sq_sz = grid_cells[idx]

            il = (r + c) % 2 == 0
            bg = light_c if il else dark_c
            tc = dark_c if il else light_c
            if sq in last_sqs: bg = high_c
            if sq in hint_sqs: bg = "#4DA6FF"
            if sq == state["selected_sq"] and not state["review_mode"]: bg = "#E6E85C"
            if sq == king_sq: bg = "#EB2D2D" if is_mate else "#FFC800"

            p = b.piece_at(sq)
            p_sym = p.symbol() if p else None
            v_flag = valid_targets.get(sq, "NO")
            badge_info = (active_rev["tag"], active_rev["col"]) if (active_rev and disp_move and disp_move.to_square == sq) else None
            is_sel_sq = (sq == state["selected_sq"] and not state["review_mode"])

            c_key = (sq, bg, p_sym, v_flag, badge_info, is_sel_sq, sq_sz)
            if cell_cache.get(idx) == c_key:
                continue
            cell_cache[idx] = c_key

            items = list()
            if c_idx == 0:
                items.append(ft.Container(alignment=ft.Alignment(-0.88, -0.88), content=ft.Text(ranks[r_idx], size=9, weight=ft.FontWeight.BOLD, color=tc)))
            if r_idx == 7:
                items.append(ft.Container(alignment=ft.Alignment(0.88, 0.88), content=ft.Text(files[c_idx], size=9, weight=ft.FontWeight.BOLD, color=tc)))

            if p_sym:
                img = piece_img(p_sym, sq_sz * 0.86)
                img.scale = 1.12 if is_sel_sq else 1.0
                items.append(ft.Container(alignment=ft.Alignment(0, 0), content=img))

            if v_flag != "NO":
                if v_flag:
                    items.append(ft.Container(border=ft.Border.all(3, "#32C3B9"), border_radius=sq_sz // 2, margin=4))
                elif p_sym:
                    items.append(ft.Container(border=ft.Border.all(3, "#CD3737"), border_radius=sq_sz // 2, margin=3))
                else:
                    items.append(ft.Container(alignment=ft.Alignment(0, 0), content=ft.Container(width=11, height=11, bgcolor="#45000000", border_radius=6)))

            if badge_info:
                b_tag, b_col = badge_info
                items.append(
                    ft.Container(
                        alignment=ft.Alignment(0.95, -0.95),
                        content=ft.Container(
                            width=17, height=17, bgcolor=b_col, border_radius=9,
                            border=ft.Border.all(1.5, "#191816"), alignment=ft.Alignment(0, 0),
                            content=ft.Text(b_tag, size=8, weight=ft.FontWeight.BOLD, color="#FFFFFF"),
                        ),
                    )
                )

            cell.bgcolor = bg
            cell.on_click = lambda e, s=sq: on_sq_click(s)
            stack.controls = items

        if active_rev:
            sq_sz = grid_cells[0][2]
            coach_box.visible = True
            coach_box.content = ft.Container(
                bgcolor="#262421", border=ft.Border.all(1.5, active_rev["col"]), border_radius=12, padding=10, width=sq_sz * 8,
                content=ft.Column(
                    spacing=5,
                    controls=[
                        ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            controls=[
                                ft.Text(f"{active_rev['tag']}  {active_rev['name']}", size=13, weight=ft.FontWeight.BOLD, color=active_rev["col"]),
                                ft.Row(
                                    spacing=2,
                                    controls=[
                                        ft.IconButton(ft.Icons.CHEVRON_LEFT, icon_size=18, on_click=lambda e: step_review(-1)),
                                        ft.IconButton(ft.Icons.CHEVRON_RIGHT, icon_size=18, on_click=lambda e: step_review(1)),
                                    ],
                                ),
                            ],
                        ),
                        ft.Text(active_rev["comment"], size=11, color="#EBEBEB"),
                    ],
                ),
            )
        else:
            coach_box.visible = False

    def request_hint(e):
        if state["hint_move"] or state["board"].is_game_over() or state["review_mode"]:
            return
        def w():
            m = get_best_bot_move(state["board"].copy(), 2)
            if m and state["running"]:
                state["hint_move"] = m
                refresh_board_fast()
                page.update()
        threading.Thread(target=w, daemon=True).start()

    def flip_board_view(e):
        state["board_flipped"] = not state["board_flipped"]
        cell_cache.clear()
        refresh_board_fast()
        page.update()

    def switch_theme(e):
        keys = list(get_themes_dict().keys())
        state["theme"] = keys[(keys.index(state["theme"]) + 1) % len(keys)]
        refresh_board_fast()
        page.update()

    def connect_online():
        try: client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        except Exception: client = mqtt.Client()

        def on_connect(c, u, f, rc, *a):
            c.subscribe(state["topic"])
            if state["online_role"] == "JOIN": send_net("JOIN_REQ")

        def on_message(c, u, msg):
            raw = msg.payload.decode("utf-8")
            if ":" not in raw: return
            sender, cnt = raw.split(":", 1)
            if sender == state["my_id"]: return
            if cnt == "JOIN_REQ" and state["online_role"] == "HOST" and state["waiting"]:
                send_net(f"START_SYNC:{state['time_mins']}")
                state["waiting"] = False
                refresh_board_fast()
                page.update()
            elif cnt.startswith("START_SYNC:") and state["online_role"] == "JOIN" and state["waiting"]:
                tv = int(cnt.split(":")[1])
                state["time_mins"] = tv
                state["w_time"] = state["b_time"] = float(tv * 60)
                state["waiting"] = False
                refresh_board_fast()
                page.update()
            elif cnt == "LEAVE":
                state["running"] = False
                show_end_card("ВЫХОД", "Соперник покинул игру", False)
                close_net()
                page.update()
            else:
                try:
                    m = chess.Move.from_uci(cnt)
                    if m in state["board"].legal_moves: execute_move(m, from_net=True)
                except Exception: pass

        client.on_connect, client.on_message = on_connect, on_message
        try:
            client.connect(BROKER, 1883, 60)
            state["mqtt"] = client
            client.loop_forever()
        except Exception:
            err_txt.value = "Нет интернета!"
            page.update()

    def timer_loop():
        while state["running"]:
            time.sleep(1.0)
            if not state["running"] or state["waiting"] or state["review_mode"] or state["time_mins"] == 0:
                continue
            if state["board"].turn == chess.WHITE:
                state["w_time"] = max(0.0, state["w_time"] - 1.0)
                if state["w_time"] == 0:
                    state["running"] = False
                    show_end_card("ВРЕМЯ!", "Чёрные победили", False)
            else:
                state["b_time"] = max(0.0, state["b_time"] - 1.0)
                if state["b_time"] == 0:
                    state["running"] = False
                    show_end_card("ВРЕМЯ!", "Белые победили", False)
            update_clocks_only()
            page.update()

    def start_game(e):
        if state["mode"] == "ONLINE":
            code = room_tf.value.strip()
            if len(code) != 5 or not code.isdigit():
                err_txt.value = "Код должен быть из 5 цифр!"
                page.update()
                return
            state["room_code"] = code
            state["online_role"] = next(iter(role_seg.selected))
            state["player_color"] = chess.WHITE if state["online_role"] == "HOST" else chess.BLACK
            state["topic"] = f"pychess_by_room_{code}"
            state["waiting"] = True
        elif state["mode"] == "BOT":
            side = next(iter(bot_side_seg.selected))
            state["player_color"] = chess.BLACK if side == "BLACK" else (random.choice([chess.WHITE, chess.BLACK]) if side == "RANDOM" else chess.WHITE)
            state["waiting"] = False
        else:
            state["player_color"] = chess.WHITE
            state["waiting"] = False

        state["board_flipped"] = (state["player_color"] == chess.BLACK)
        err_txt.value = ""
        state["board"] = chess.Board()
        if state["mode"] != "ONLINE":
            p_rng = range(8, 16) if state["player_color"] == chess.WHITE else range(48, 56)
            if "QUEEN" in state["active_cheats"]:
                for sq in p_rng: state["board"].set_piece_at(sq, chess.Piece(chess.QUEEN, state["player_color"]))
            elif "KNIGHT" in state["active_cheats"]:
                for sq in p_rng: state["board"].set_piece_at(sq, chess.Piece(chess.KNIGHT, state["player_color"]))

        state["bot_level"] = int(next(iter(bot_seg.selected)))
        state["time_mins"] = int(next(iter(time_seg.selected)))
        state["w_time"] = state["b_time"] = float(state["time_mins"] * 60)
        state["selected_sq"] = None
        state["valid_moves"] = list()
        state["last_move"] = None
        state["hint_move"] = None
        state["promo_move"] = None
        state["reviews"] = list()
        state["review_mode"] = False
        state["eval_white"] = 0
        state["good_streak"] = 0
        state["bot_say"] = get_bot_phrase("start") if state["mode"] == "BOT" else ""
        state["running"] = True
        overlay_box.visible = False

        is_w = (state["player_color"] == chess.WHITE)
        levels = ("Новичок", "Любитель", "Мастер")
        top_name_txt.value = f"Бот ({levels[state['bot_level']]})" if state["mode"] == "BOT" else ("Соперник" if state["mode"] == "ONLINE" else "Чёрные")
        bot_name_txt.value = "Вы (Белые)" if is_w else ("Вы (Чёрные)" if state["mode"] in ("ONLINE", "BOT") else "Белые")

        build_board_grid()
        lobby_card.visible = False
        game_screen.visible = True
        refresh_board_fast()
        page.update()

        threading.Thread(target=timer_loop, daemon=True).start()
        if state["mode"] == "ONLINE":
            threading.Thread(target=connect_online, daemon=True).start()
        elif state["mode"] == "BOT" and state["player_color"] == chess.BLACK:
            state["bot_thinking"] = True
            update_bars()
            page.update()
            def first_bot_move():
                t0 = time.time()
                b_copy = state["board"].copy()
                bm = get_best_bot_move(b_copy, state["bot_level"])
                elapsed = time.time() - t0
                if bm:
                    time.sleep(compute_human_delay(b_copy, bm, elapsed))
                state["bot_thinking"] = False
                if bm and state["running"]:
                    execute_move(bm, from_net=True)
            threading.Thread(target=first_bot_move, daemon=True).start()

    def to_lobby(e):
        state["running"] = False
        close_net()
        game_screen.visible = False
        lobby_card.visible = True
        page.update()

    lobby_card = ft.Container(
        width=370, bgcolor="#252320", border=ft.Border.all(2, "#3E3B37"), border_radius=20, padding=16,
        content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=12,
            controls=[
                ft.Row([piece_img("N", 42), ft.Column([ft.Text("CHESS PRO", size=24, weight=ft.FontWeight.BOLD, color="#FAFAFA"), ft.Text("Умный ИИ • Онлайн • Тренер", size=11, color="#9B9892")], spacing=0)], alignment=ft.MainAxisAlignment.CENTER),
                tab_seg,
                tab_play_view,
                tab_style_view,
                tab_secrets_view,
                ft.Button("▶  НАЧАТЬ ПАРТИЮ", bgcolor="#81B64C", color="#FFFFFF", width=310, height=50, on_click=start_game),
                err_txt,
            ],
        ),
    )

    eval_bar_row = ft.Row(
        alignment=ft.MainAxisAlignment.CENTER, spacing=6,
        controls=[
            ft.Container(width=320, height=14, bgcolor="#34322E", border_radius=7, clip_behavior=ft.ClipBehavior.HARD_EDGE, content=ft.Row([eval_fill_w], spacing=0)),
            eval_lbl_txt,
        ],
    )

    game_screen = ft.Column(
        visible=False, horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=4,
        controls=[
            ft.Container(
                bgcolor="#181715", padding=5,
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Row([
                            ft.Button("Доска", bgcolor="#32302D", color="#FFFFFF", height=30, on_click=switch_theme),
                            ft.IconButton(ft.Icons.FLIP_CAMERA_ANDROID, icon_size=18, tooltip="Перевернуть", on_click=flip_board_view),
                            ft.Button("Подсказка", bgcolor="#375F91", color="#FFFFFF", height=30, on_click=request_hint),
                        ], spacing=2),
                        top_badge,
                        ft.Row([
                            ft.IconButton(ft.Icons.REFRESH, icon_size=18, tooltip="Заново", on_click=start_game),
                            ft.Button("Меню", bgcolor="#963737", color="#FFFFFF", height=30, on_click=to_lobby),
                        ], spacing=2),
                    ],
                ),
            ),
            eval_bar_row,
            ft.Container(padding=ft.Padding.symmetric(horizontal=12), content=moves_strip),
            ft.Container(
                padding=ft.Padding.symmetric(horizontal=10),
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Row([ft.Container(bgcolor="#34322E", border_radius=6, padding=2, content=piece_img("k", 26)), ft.Column([top_name_txt, bot_speech_txt, top_cap_row], spacing=1)], spacing=8),
                        top_clk_box,
                    ],
                ),
            ),
            ft.Stack([
                ft.Container(bgcolor="#161513", padding=3, border_radius=6, content=board_col),
                ft.Container(alignment=ft.Alignment(0, 0), content=overlay_box),
            ]),
            ft.Container(
                padding=ft.Padding.symmetric(horizontal=10),
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Row([ft.Container(bgcolor="#34322E", border_radius=6, padding=2, content=piece_img("K", 26)), ft.Column([bot_name_txt, bot_cap_row], spacing=1)], spacing=8),
                        bot_clk_box,
                    ],
                ),
            ),
            coach_box,
        ],
    )

    page.on_resize = lambda e: (build_board_grid(), refresh_board_fast(), page.update()) if game_screen.visible else None
    page.add(lobby_card, game_screen)

ft.run(main)
