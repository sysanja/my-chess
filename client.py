import pygame
import chess
import threading
import sys
import uuid
import os
import math
import time
import random
import paho.mqtt.client as mqtt
from graphics import THEMES, Button, draw_piece_graphic
from bot import get_best_bot_move, classify_move, format_eval_text, get_bot_phrase
from lobby import LobbyMenu, TIME_OPTIONS
from sounds import SND_MOVE, SND_CAPTURE, SND_CHECK

WIDTH, HEIGHT = 1280, 720
BOARD_SIZE = 560
BOARD_X = 110
BOARD_Y = 82
SQ_SIZE = BOARD_SIZE // 8
FPS = 60
BROKER = "broker.emqx.io"
VALS = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}

pygame.init()
display_surf = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
screen = pygame.Surface((WIDTH, HEIGHT)).convert()
is_fullscreen = True
pygame.display.set_caption("Chess Pro")
clock = pygame.time.Clock()

font_xs = pygame.font.SysFont("segoeui", 13, bold=True)
font_sm = pygame.font.SysFont("segoeui", 15, bold=True)
font_md = pygame.font.SysFont("segoeui", 21, bold=True)
font_lg = pygame.font.SysFont("segoeui", 34, bold=True)
font_xl = pygame.font.SysFont("segoeui", 44, bold=True)

def get_scale_rect():
    dw, dh = display_surf.get_size()
    scale = min(dw / WIDTH, dh / HEIGHT)
    nw, nh = int(WIDTH * scale), int(HEIGHT * scale)
    return pygame.Rect((dw - nw) // 2, (dh - nh) // 2, nw, nh), scale

def map_mouse_pos(pos):
    rect, scale = get_scale_rect()
    return (int((pos[0] - rect.x) / scale), int((pos[1] - rect.y) / scale))

def toggle_fullscreen():
    global display_surf, is_fullscreen
    is_fullscreen = not is_fullscreen
    display_surf = pygame.display.set_mode((0, 0), pygame.FULLSCREEN) if is_fullscreen else pygame.display.set_mode((WIDTH, HEIGHT))

class ChessApp:
    def __init__(self):
        self.state = "LOBBY"
        self.lobby = LobbyMenu(WIDTH, HEIGHT, font_xs, font_sm, font_md, font_lg)
        self.error_msg = ""
        self.my_id = str(uuid.uuid4())[:8]
        self.sound_on = True
        self.board_cache_key = None
        self.board_cache_surf = None

        self.update_toast_until = 0
        flag_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "updated.flag")
        if os.path.exists(flag_path):
            try:
                os.remove(flag_path)
            except Exception:
                pass
            self.update_toast_until = pygame.time.get_ticks() + 5000

        self.side_x = 710
        self.side_w = 530
        self.btn_top_theme = Button(self.side_x, 26, 118, 36, "Доска", font_xs)
        self.btn_top_sound = Button(self.side_x + 126, 26, 118, 36, "Звук: Вкл", font_xs)
        self.btn_top_hint = Button(self.side_x + 252, 26, 132, 36, "Подсказка", font_xs, color=(55, 95, 145))
        self.btn_top_menu = Button(self.side_x + 392, 26, 138, 36, "В меню", font_xs, color=(150, 55, 55))
        self.btn_top_restart = Button(self.side_x, HEIGHT - 64, 255, 42, "Начать заново", font_sm)
        self.btn_toggle_review = Button(self.side_x + 275, HEIGHT - 64, 255, 42, "Режим разбора", font_sm, color=(45, 125, 165))
        self.btn_rev_prev = Button(self.side_x + 20, 445, 235, 40, "< Предыдущий ход", font_xs)
        self.btn_rev_next = Button(self.side_x + 275, 445, 235, 40, "Следующий ход >", font_xs)
        self.btn_review = Button(BOARD_X + 35, BOARD_Y + 355, 235, 46, "Разбор с тренером", font_sm, color=(45, 125, 165))
        self.btn_rematch = Button(BOARD_X + 290, BOARD_Y + 355, 235, 46, "Сыграть ещё раз", font_sm)
        self.reset_game_vars()

    def reset_game_vars(self):
        self.board = chess.Board()
        self.selected_sq = None
        self.valid_moves = []
        self.last_move = None
        self.hint_move = None
        self.player_color = chess.WHITE
        self.mqtt_client = None
        self.topic = ""
        self.promo_move = None
        mins = TIME_OPTIONS[self.lobby.time_idx]
        self.use_timer = (mins > 0)
        self.w_time = self.b_time = float(mins * 60)
        self.last_tick = pygame.time.get_ticks()
        self.timeout_winner = None
        self.animating = False
        self.anim_items = []
        self.anim_progress = 0.0
        self.bot_thinking = False
        self.check_banner_until = 0
        self.move_reviews = []
        self.review_mode = False
        self.review_step = 0
        self.current_eval_white = 0
        self.display_eval_white = 0.0
        self.good_streak = 0
        self.bot_say = get_bot_phrase("start") if self.lobby.mode == "BOT" else ""
    def apply_cheats(self):
        if self.lobby.mode == "ONLINE":
            return
        pawn_range = range(8, 16) if self.player_color == chess.WHITE else range(48, 56)
        if "QUEEN" in self.lobby.active_cheats:
            for sq in pawn_range:
                self.board.set_piece_at(sq, chess.Piece(chess.QUEEN, self.player_color))
        elif "KNIGHT" in self.lobby.active_cheats:
            for sq in pawn_range:
                self.board.set_piece_at(sq, chess.Piece(chess.KNIGHT, self.player_color))

    def send_cloud(self, text):
        if self.mqtt_client and self.topic:
            self.mqtt_client.publish(self.topic, f"{self.my_id}:{text}")

    def start_game(self):
        self.reset_game_vars()
        self.error_msg = ""
        if self.lobby.mode == "ONLINE":
            self.topic = f"pychess_by_room_{self.lobby.room_code}"
            self.player_color = chess.WHITE if self.lobby.online_role == "HOST" else chess.BLACK
            self.state = "WAITING"
            threading.Thread(target=self.connect_cloud, daemon=True).start()
        else:
            if self.lobby.mode == "BOT":
                if self.lobby.bot_side == "BLACK":
                    self.player_color = chess.BLACK
                elif self.lobby.bot_side == "RANDOM":
                    self.player_color = random.choice([chess.WHITE, chess.BLACK])
                else:
                    self.player_color = chess.WHITE
            self.apply_cheats()
            self.state = "PLAYING"
            self.last_tick = pygame.time.get_ticks()

    def connect_cloud(self):
        try:
            client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        except Exception:
            client = mqtt.Client()

        def on_connect(c, u, f, rc, *a):
            c.subscribe(self.topic)
            if self.lobby.online_role == "JOIN":
                self.send_cloud("JOIN_REQ")

        def on_message(c, u, msg):
            p = msg.payload.decode('utf-8')
            if ":" not in p:
                return
            s, cnt = p.split(":", 1)
            if s == self.my_id:
                return
            if cnt == "JOIN_REQ" and self.lobby.online_role == "HOST" and self.state == "WAITING":
                self.send_cloud(f"START_SYNC:{TIME_OPTIONS[self.lobby.time_idx]}")
                self.state = "PLAYING"
                self.last_tick = pygame.time.get_ticks()
            elif cnt.startswith("START_SYNC:") and self.lobby.online_role == "JOIN" and self.state == "WAITING":
                tv = int(cnt.split(":")[1])
                self.use_timer = (tv > 0)
                self.w_time = self.b_time = float(tv * 60)
                self.state = "PLAYING"
                self.last_tick = pygame.time.get_ticks()
            elif cnt == "LEAVE" and self.state == "PLAYING":
                self.error_msg = "Соперник вышел из комнаты!"
                self.close_cloud()
                self.state = "LOBBY"
            elif self.state == "PLAYING":
                try:
                    m = chess.Move.from_uci(cnt)
                    if m in self.board.legal_moves:
                        self.execute_move(m, send_net=False)
                except Exception:
                    pass

        client.on_connect, client.on_message = on_connect, on_message
        try:
            client.connect(BROKER, 1883, 60)
            self.mqtt_client = client
            client.loop_forever()
        except Exception:
            self.error_msg = "Нет подключения к интернету!"
            self.state = "LOBBY"

    def close_cloud(self):
        if self.mqtt_client:
            try:
                self.send_cloud("LEAVE")
                self.mqtt_client.disconnect()
            except Exception:
                pass
            self.mqtt_client = None

    def sq_to_coords(self, sq):
        c, r = chess.square_file(sq), 7 - chess.square_rank(sq)
        if self.player_color == chess.BLACK:
            c, r = 7 - c, 7 - r
        return BOARD_X + c * SQ_SIZE, BOARD_Y + r * SQ_SIZE

    def coords_to_sq(self, x, y):
        if x < BOARD_X or x >= BOARD_X + BOARD_SIZE or y < BOARD_Y or y >= BOARD_Y + BOARD_SIZE:
            return None
        c, r = (x - BOARD_X) // SQ_SIZE, (y - BOARD_Y) // SQ_SIZE
        if self.player_color == chess.BLACK:
            c, r = 7 - c, 7 - r
        return chess.square(c, 7 - r)

    def _get_cached_board(self, theme_name, is_w_bottom):
        key = (theme_name, is_w_bottom)
        if self.board_cache_key != key:
            light_col, dark_col, _ = THEMES[theme_name]
            surf = pygame.Surface((BOARD_SIZE + 8, BOARD_SIZE + 8)).convert()
            pygame.draw.rect(surf, (22, 21, 19), (0, 0, BOARD_SIZE + 8, BOARD_SIZE + 8), border_radius=6)
            files = "abcdefgh" if is_w_bottom else "hgfedcba"
            ranks = "87654321" if is_w_bottom else "12345678"
            for r in range(8):
                for c in range(8):
                    il = (r + c) % 2 == 0
                    col, tc = (light_col, dark_col) if il else (dark_col, light_col)
                    x, y = 4 + c * SQ_SIZE, 4 + r * SQ_SIZE
                    pygame.draw.rect(surf, col, (x, y, SQ_SIZE, SQ_SIZE))
                    if c == 0:
                        surf.blit(font_xs.render(ranks[r], True, tc), (x + 4, y + 3))
                    if r == 7:
                        surf.blit(font_xs.render(files[c], True, tc), (x + SQ_SIZE - 13, y + SQ_SIZE - 19))
            self.board_cache_key = key
            self.board_cache_surf = surf
        return self.board_cache_surf

    def compute_human_delay(self, board_before, move, elapsed_calc):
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

    def execute_move(self, move, send_net=True):
        board_before = self.board.copy()
        mover_color = self.board.turn
        san_str = board_before.san(move)
        is_cap = self.board.is_capture(move)
        is_castle = self.board.is_castling(move)
        is_bot_move = (self.lobby.mode == "BOT" and mover_color != self.player_color)

        self.animating = True
        self.anim_progress = 0.0
        self.anim_items = [(self.board.piece_at(move.from_square).symbol(), self.sq_to_coords(move.from_square), self.sq_to_coords(move.to_square), move.to_square)]
        if is_castle:
            rank = chess.square_rank(move.from_square)
            r_from, r_to = (chess.square(7, rank), chess.square(5, rank)) if chess.square_file(move.to_square) == 6 else (chess.square(0, rank), chess.square(3, rank))
            self.anim_items.append(('R' if mover_color == chess.WHITE else 'r', self.sq_to_coords(r_from), self.sq_to_coords(r_to), r_to))

        self.board.push(move)
        self.last_move = move
        self.hint_move = None
        self.selected_sq = None
        self.valid_moves = []

        if is_bot_move:
            if self.board.is_check():
                self.bot_say = get_bot_phrase("bot_check")
            elif is_cap:
                self.bot_say = get_bot_phrase("bot_capture")
            else:
                bot_sign = 1 if mover_color == chess.WHITE else -1
                ev_bot = self.current_eval_white * bot_sign
                if ev_bot >= 220 and random.random() < 0.55:
                    self.bot_say = get_bot_phrase("bot_winning")
                elif ev_bot <= -220 and random.random() < 0.55:
                    self.bot_say = get_bot_phrase("bot_losing")
                elif random.random() < 0.45:
                    self.bot_say = get_bot_phrase("normal")

        entry = dict(move=move, san=san_str, move_num=board_before.fullmove_number, color=mover_color, fen_after=self.board.fen(), tag="...", name="Тренер анализирует...", badge_col=(120, 120, 120), best=None, eval_white=self.current_eval_white, comment="Идёт оценка позиции...")
        self.move_reviews.append(entry)

        def analyze_worker():
            res = classify_move(board_before, move)
            comment = res["comment"]
            if not is_bot_move:
                if res["tag"] in ("!!", "★", "✓"):
                    self.good_streak += 1
                    if self.good_streak >= 3:
                        comment += f" Серия: {self.good_streak} точных хода подряд!"
                    if self.lobby.mode == "BOT" and res["tag"] in ("!!", "★") and random.random() < 0.5:
                        self.bot_say = get_bot_phrase("player_good")
                else:
                    self.good_streak = 0
                    if self.lobby.mode == "BOT" and res["tag"] in ("?", "??") and random.random() < 0.7:
                        self.bot_say = get_bot_phrase("player_blunder")
            entry.update(tag=res["tag"], name=res["name"], badge_col=res["color"], best=res["best"], eval_white=res["eval_white"], comment=comment)
            if self.move_reviews and self.move_reviews[-1] is entry:
                self.current_eval_white = res["eval_white"]

        threading.Thread(target=analyze_worker, daemon=True).start()
        if self.board.is_check():
            self.check_banner_until = pygame.time.get_ticks() + 1800
            if self.sound_on:
                SND_CHECK.play()
        elif is_cap:
            if self.sound_on:
                SND_CAPTURE.play()
        else:
            if self.sound_on:
                SND_MOVE.play()
        if send_net and self.lobby.mode == "ONLINE":
            self.send_cloud(move.uci())
            
    def request_hint(self):
        if self.hint_move or self.board.is_game_over() or self.animating or self.review_mode:
            return
        if self.lobby.mode in ("ONLINE", "BOT") and self.board.turn != self.player_color:
            return
        def worker():
            m = get_best_bot_move(self.board.copy(), 2)
            if m and self.state == "PLAYING":
                self.hint_move = m
        threading.Thread(target=worker, daemon=True).start()

    def get_captured(self, target_board):
        start = {chess.PAWN: 8, chess.KNIGHT: 2, chess.BISHOP: 2, chess.ROOK: 2, chess.QUEEN: 1}
        w_lost, b_lost, w_score, b_score = [], [], 0, 0
        for pt, cnt in start.items():
            wc, bc = len(target_board.pieces(pt, chess.WHITE)), len(target_board.pieces(pt, chess.BLACK))
            w_score += wc * VALS[pt]
            b_score += bc * VALS[pt]
            w_lost.extend([chess.Piece(pt, chess.WHITE).symbol()] * max(0, cnt - wc))
            b_lost.extend([chess.Piece(pt, chess.BLACK).symbol()] * max(0, cnt - bc))
        return w_lost, b_lost, w_score - b_score

    def calc_accuracy(self, color):
        weights = {"!!": 100, "★": 100, "✓": 88, "?!": 65, "?": 35, "??": 10}
        vals = [weights[r["tag"]] for r in self.move_reviews if r["color"] == color and r["tag"] in weights]
        return int(sum(vals) / len(vals)) if vals else 100

    def draw_arrow(self, sq_from, sq_to, color=(129, 182, 76)):
        x1, y1 = self.sq_to_coords(sq_from)
        x2, y2 = self.sq_to_coords(sq_to)
        p1, p2 = (x1 + SQ_SIZE // 2, y1 + SQ_SIZE // 2), (x2 + SQ_SIZE // 2, y2 + SQ_SIZE // 2)
        pygame.draw.line(screen, color, p1, p2, 7)
        angle = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
        head = 18
        left = (p2[0] - head * math.cos(angle - 0.45), p2[1] - head * math.sin(angle - 0.45))
        right = (p2[0] - head * math.cos(angle + 0.45), p2[1] - head * math.sin(angle + 0.45))
        pygame.draw.polygon(screen, color, [p2, left, right])

    def _draw_wrapped_text(self, text, x, y, max_w, font, color, line_h=21):
        line, cur_y = "", y
        for w in text.split(" "):
            test = (line + " " + w).strip()
            if font.size(test)[0] <= max_w:
                line = test
            else:
                screen.blit(font.render(line, True, color), (x, cur_y))
                cur_y += line_h
                line = w
        if line:
            screen.blit(font.render(line, True, color), (x, cur_y))

    def _draw_eval_bar(self, eval_white, is_w_bottom):
        bar_rect = pygame.Rect(52, BOARD_Y, 36, BOARD_SIZE)
        pygame.draw.rect(screen, (22, 21, 19), bar_rect.inflate(4, 4), border_radius=6)
        clamped = max(-900, min(900, eval_white))
        w_ratio = max(0.05, min(0.95, 1.0 / (1.0 + math.exp(-clamped / 260.0))))
        if is_w_bottom:
            b_h = int(BOARD_SIZE * (1.0 - w_ratio))
            pygame.draw.rect(screen, (42, 40, 38), (bar_rect.x, bar_rect.y, bar_rect.w, b_h), border_top_left_radius=5, border_top_right_radius=5)
            pygame.draw.rect(screen, (242, 240, 235), (bar_rect.x, bar_rect.y + b_h, bar_rect.w, BOARD_SIZE - b_h), border_bottom_left_radius=5, border_bottom_right_radius=5)
        else:
            w_h = int(BOARD_SIZE * w_ratio)
            pygame.draw.rect(screen, (242, 240, 235), (bar_rect.x, bar_rect.y, bar_rect.w, w_h), border_top_left_radius=5, border_top_right_radius=5)
            pygame.draw.rect(screen, (42, 40, 38), (bar_rect.x, bar_rect.y + w_h, bar_rect.w, BOARD_SIZE - w_h), border_bottom_left_radius=5, border_bottom_right_radius=5)
        pygame.draw.line(screen, (129, 182, 76), (bar_rect.x, bar_rect.centery), (bar_rect.right, bar_rect.centery), 2)
        lbl = format_eval_text(eval_white)
        t_s = font_xs.render(lbl, True, (25, 24, 22) if eval_white >= 0 else (240, 240, 240))
        ty = (bar_rect.bottom - 20) if (eval_white >= 0) == is_w_bottom else (bar_rect.y + 6)
        screen.blit(t_s, (bar_rect.centerx - t_s.get_width() // 2, ty))

    def update(self):
        if self.state != "PLAYING":
            return
        now = pygame.time.get_ticks()
        dt, self.last_tick = (now - self.last_tick) / 1000.0, now
        target_eval = self.move_reviews[self.review_step]["eval_white"] if (self.review_mode and self.move_reviews) else self.current_eval_white
        self.display_eval_white += (target_eval - self.display_eval_white) * 0.18
        if self.animating:
            self.anim_progress = min(1.0, self.anim_progress + (0.27 if "FLASH" in self.lobby.active_cheats else 0.11))
            if self.anim_progress == 1.0:
                self.animating = False
                self.anim_items = []
        if not self.board.is_game_over() and not self.timeout_winner:
            if self.use_timer:
                if self.board.turn == chess.WHITE:
                    self.w_time = max(0.0, self.w_time - dt)
                    if self.w_time == 0:
                        self.timeout_winner = "Чёрные победили по времени"
                else:
                    self.b_time = max(0.0, self.b_time - dt)
                    if self.b_time == 0:
                        self.timeout_winner = "Белые победили по времени"
            if self.lobby.mode == "BOT" and self.board.turn != self.player_color and not self.animating and not self.bot_thinking:
                self.bot_thinking = True
                def worker():
                    t0 = time.time()
                    b_copy = self.board.copy()
                    m = get_best_bot_move(b_copy, self.lobby.bot_level)
                    elapsed = time.time() - t0
                    if m:
                        time.sleep(self.compute_human_delay(b_copy, m, elapsed))
                    if m and self.state == "PLAYING":
                        self.execute_move(m, send_net=False)
                    self.bot_thinking = False
                threading.Thread(target=worker, daemon=True).start()

    def draw_player_bar(self, y, name, is_white_side, time_sec, is_active, captured, adv, speech=""):
        pygame.draw.rect(screen, (52, 50, 46), (BOARD_X, y, 42, 42), border_radius=8)
        draw_piece_graphic(screen, "K" if is_white_side else "k", BOARD_X + 4, y + 4, 34)
        name_surf = font_sm.render(name, True, (245, 245, 245))
        screen.blit(name_surf, (BOARD_X + 52, y + 1))
        if speech:
            sp_surf = font_xs.render(f"«{speech}»", True, (168, 208, 141))
            screen.blit(sp_surf, (BOARD_X + 52, y + 21))
        else:
            for i, sym in enumerate(captured[:15]):
                draw_piece_graphic(screen, sym, BOARD_X + 50 + i * 16, y + 20, 22)
            if adv > 0:
                screen.blit(font_xs.render(f"+{adv}", True, (180, 178, 172)), (BOARD_X + 54 + len(captured[:15]) * 16, y + 22))
        fmt = "∞" if not self.use_timer else f"{int(time_sec)//60:02d}:{int(time_sec)%60:02d}"
        clk_rect = pygame.Rect(BOARD_X + BOARD_SIZE - 115, y, 115, 42)
        pygame.draw.rect(screen, (129, 182, 76) if is_active else (44, 42, 39), clk_rect, border_radius=8)
        t_surf = font_md.render(fmt, True, (255, 255, 255) if is_active else (165, 162, 156))
        screen.blit(t_surf, (clk_rect.centerx - t_surf.get_width() // 2, clk_rect.centery - t_surf.get_height() // 2))

    def _draw_side_panel(self, disp_board, active_rev):
        self.btn_top_theme.draw(screen)
        self.btn_top_sound.text = "Звук: Вкл" if self.sound_on else "Звук: Выкл"
        self.btn_top_sound.draw(screen, self.sound_on)
        self.btn_top_hint.draw(screen, self.hint_move is not None)
        self.btn_top_menu.draw(screen)

        coach_card = pygame.Rect(self.side_x, 78, self.side_w, 185)
        pygame.draw.rect(screen, (38, 36, 33), coach_card, border_radius=14)
        pygame.draw.rect(screen, active_rev["badge_col"] if active_rev else (65, 62, 58), coach_card, 2, border_radius=14)
        screen.blit(font_xs.render(f"ТОЧНОСТЬ:   Белые {self.calc_accuracy(chess.WHITE)}%   •   Чёрные {self.calc_accuracy(chess.BLACK)}%", True, (175, 172, 166)), (coach_card.x + 18, coach_card.y + 14))

        if active_rev:
            tag_box = pygame.Rect(coach_card.x + 18, coach_card.y + 44, 44, 44)
            pygame.draw.rect(screen, active_rev["badge_col"], tag_box, border_radius=10)
            tg_s = font_md.render(active_rev["tag"], True, (255, 255, 255))
            screen.blit(tg_s, (tag_box.centerx - tg_s.get_width() // 2, tag_box.centery - tg_s.get_height() // 2))
            side_lbl = "Белые" if active_rev["color"] == chess.WHITE else "Чёрные"
            screen.blit(font_md.render(f"{side_lbl}: {active_rev['name']}", True, active_rev["badge_col"]), (tag_box.right + 14, coach_card.y + 44))
            screen.blit(font_xs.render(f"Оценка позиции: {format_eval_text(active_rev['eval_white'])}", True, (195, 192, 186)), (tag_box.right + 14, coach_card.y + 72))
            self._draw_wrapped_text(active_rev["comment"], coach_card.x + 18, coach_card.y + 102, self.side_w - 36, font_sm, (238, 236, 230))
        else:
            screen.blit(font_md.render("Тренер на связи", True, (235, 235, 235)), (coach_card.x + 18, coach_card.y + 52))
            self._draw_wrapped_text("Сделайте первый ход — тренер оценит его в реальном времени и подскажет лучшие продолжения.", coach_card.x + 18, coach_card.y + 88, self.side_w - 36, font_sm, (170, 168, 162))

        hist_card = pygame.Rect(self.side_x, 276, self.side_w, 360)
        pygame.draw.rect(screen, (38, 36, 33), hist_card, border_radius=14)
        pygame.draw.rect(screen, (60, 57, 53), hist_card, 1, border_radius=14)
        hdr_txt = f"Разбор партии: ход {self.review_step + 1} из {len(self.move_reviews)}" if self.review_mode else f"Лента ходов (всего полуходов: {len(self.move_reviews)})"
        total = len(self.move_reviews)
        start_idx = max(0, (self.review_step - 5) if self.review_mode else (total - 12))
        for idx, rev in enumerate(self.move_reviews[start_idx:start_idx + 12]):
            real_idx = start_idx + idx
            col, row = idx % 2, idx // 2
            item_w = (self.side_w - 48) // 2
            ix, iy = hist_card.x + 18 + col * (item_w + 12), hist_card.y + 46 + row * 42
            is_cur = (self.review_mode and real_idx == self.review_step) or (not self.review_mode and real_idx == total - 1)
            r_box = pygame.Rect(ix, iy, item_w, 36)
            pygame.draw.rect(screen, (58, 55, 50) if is_cur else (45, 43, 39), r_box, border_radius=8)
            if is_cur:
                pygame.draw.rect(screen, rev["badge_col"], r_box, 1, border_radius=8)
            prefix = f"{rev['move_num']}." if rev["color"] == chess.WHITE else f"{rev['move_num']}..."
            screen.blit(font_sm.render(f"{prefix} {rev['san']}", True, (245, 245, 245)), (ix + 10, iy + 8))
            b_pill = pygame.Rect(r_box.right - 38, iy + 6, 30, 24)
            pygame.draw.rect(screen, rev["badge_col"], b_pill, border_radius=6)
            t_s = font_xs.render(rev["tag"], True, (255, 255, 255))
            screen.blit(t_s, (b_pill.centerx - t_s.get_width() // 2, b_pill.centery - t_s.get_height() // 2))

        if self.review_mode and self.move_reviews:
            self.btn_rev_prev.rect.y = self.btn_rev_next.rect.y = hist_card.bottom - 52
            self.btn_rev_prev.draw(screen, self.review_step > 0)
            self.btn_rev_next.draw(screen, self.review_step < len(self.move_reviews) - 1)
        if self.lobby.mode != "ONLINE":
            self.btn_top_restart.draw(screen)
        if self.move_reviews:
            self.btn_toggle_review.text = "Вернуться в игру" if self.review_mode else "Режим разбора"
            self.btn_toggle_review.draw(screen, self.review_mode)

    def draw_game(self):
        screen.fill((30, 28, 26))
        if self.state == "WAITING":
            card = pygame.Rect(WIDTH // 2 - 240, HEIGHT // 2 - 90, 480, 170)
            pygame.draw.rect(screen, (44, 42, 39), card, border_radius=16)
            pygame.draw.rect(screen, (129, 182, 76), card, 2, border_radius=16)
            t1 = font_md.render(f"Комната #{self.lobby.room_code}", True, (255, 255, 255))
            t2 = font_sm.render("Ожидание подключения соперника...", True, (180, 178, 172))
            screen.blit(t1, (WIDTH // 2 - t1.get_width() // 2, card.y + 36))
            screen.blit(t2, (WIDTH // 2 - t2.get_width() // 2, card.y + 84))
            self.btn_top_menu.draw(screen)
            return

        active_rev = self.move_reviews[self.review_step] if (self.review_mode and self.move_reviews) else (self.move_reviews[-1] if self.move_reviews else None)
        disp_board = chess.Board(active_rev["fen_after"]) if (self.review_mode and active_rev) else self.board
        disp_move = active_rev["move"] if (self.review_mode and active_rev) else self.last_move

        themes = self.lobby.get_available_themes()
        cur_theme_name = themes[self.lobby.theme_idx % len(themes)]
        _, _, high_col = THEMES[cur_theme_name]
        w_lost, b_lost, diff = self.get_captured(disp_board)
        is_w_bottom = (self.player_color == chess.WHITE)

        self._draw_eval_bar(self.display_eval_white, is_w_bottom)
        if self.lobby.mode == "BOT":
            base_bot = "Бот (" + ["Новичок", "Любитель", "Мастер"][self.lobby.bot_level] + ")"
            top_name = f"{base_bot} • думает..." if self.bot_thinking else base_bot
        else:
            top_name = "Соперник" if self.lobby.mode == "ONLINE" else "Чёрные"
        bot_name = "Вы (Белые)" if is_w_bottom else ("Вы (Чёрные)" if self.lobby.mode in ["ONLINE", "BOT"] else "Белые")
              self.draw_player_bar(28, top_name, not is_w_bottom, self.b_time if is_w_bottom else self.w_time, not self.review_mode and disp_board.turn != self.player_color, w_lost if is_w_bottom else b_lost, -diff if is_w_bottom else diff, self.bot_say if self.lobby.mode == "BOT" else "")
        screen.blit(self._get_cached_board(cur_theme_name, is_w_bottom), (BOARD_X - 4, BOARD_Y - 4))

        for sq in ([disp_move.from_square, disp_move.to_square] if disp_move else []):
            s = pygame.Surface((SQ_SIZE, SQ_SIZE), pygame.SRCALPHA)
            s.fill((*high_col, 145))
            screen.blit(s, self.sq_to_coords(sq))

        if self.hint_move and not self.review_mode:

            for sq in [self.hint_move.from_square, self.hint_move.to_square]:
                hx, hy = self.sq_to_coords(sq)
                hs = pygame.Surface((SQ_SIZE, SQ_SIZE), pygame.SRCALPHA)
                hs.fill((60, 150, 245, 160))
                screen.blit(hs, (hx, hy))
                pygame.draw.rect(screen, (90, 180, 255), (hx, hy, SQ_SIZE, SQ_SIZE), 3)
        if self.selected_sq is not None and not self.review_mode:
            s = pygame.Surface((SQ_SIZE, SQ_SIZE), pygame.SRCALPHA)
            s.fill((*high_col, 190))
            screen.blit(s, self.sq_to_coords(self.selected_sq))

        is_mate = disp_board.is_checkmate()
        if disp_board.is_check() or is_mate:
            king_sq = disp_board.king(disp_board.turn)
            if king_sq is not None:
                kx, ky = self.sq_to_coords(king_sq)
                glow = pygame.Surface((SQ_SIZE, SQ_SIZE), pygame.SRCALPHA)
                glow.fill((235, 45, 45, 210) if is_mate else (255, 200, 0, 195))
                screen.blit(glow, (kx, ky))
                pygame.draw.rect(screen, (255, 70, 70) if is_mate else (255, 225, 40), (kx, ky, SQ_SIZE, SQ_SIZE), 4)

        if not self.review_mode:
            for m in self.valid_moves:
                x, y = self.sq_to_coords(m.to_square)
                cx, cy = x + SQ_SIZE // 2, y + SQ_SIZE // 2
                if disp_board.is_castling(m):
                    pygame.draw.circle(screen, (50, 195, 185), (cx, cy), SQ_SIZE // 2 - 8, 4)
                    c_lbl = font_xs.render("0-0", True, (255, 255, 255))
                    badge_r = pygame.Rect(cx - 16, y + SQ_SIZE - 20, 32, 16)
                    pygame.draw.rect(screen, (35, 130, 125), badge_r, border_radius=4)
                    screen.blit(c_lbl, (badge_r.centerx - c_lbl.get_width() // 2, badge_r.centery - c_lbl.get_height() // 2))
                elif disp_board.piece_at(m.to_square):
                    pygame.draw.circle(screen, (205, 55, 55), (cx, cy), SQ_SIZE // 2 - 4, 4)
                else:
                    dot = pygame.Surface((SQ_SIZE, SQ_SIZE), pygame.SRCALPHA)
                    pygame.draw.circle(dot, (0, 0, 0, 65), (SQ_SIZE // 2, SQ_SIZE // 2), 10)
                    screen.blit(dot, (x, y))

        anim_targets = {item[3] for item in self.anim_items} if (self.animating and not self.review_mode) else set()
        for sq, p in disp_board.piece_map().items():
            if sq not in anim_targets:
                draw_piece_graphic(screen, p.symbol(), *self.sq_to_coords(sq), SQ_SIZE)
        if self.animating and not self.review_mode:
            t = 1 - (1 - self.anim_progress) ** 3
            for sym, st_pos, en_pos, _ in self.anim_items:
                draw_piece_graphic(screen, sym, st_pos[0] + (en_pos[0] - st_pos[0]) * t, st_pos[1] + (en_pos[1] - st_pos[1]) * t, SQ_SIZE)

        if active_rev and disp_move and (not self.animating or self.review_mode):
            bx, by = self.sq_to_coords(disp_move.to_square)
            pygame.draw.circle(screen, active_rev["badge_col"], (bx + SQ_SIZE - 13, by + 13), 12)
            pygame.draw.circle(screen, (25, 24, 22), (bx + SQ_SIZE - 13, by + 13), 12, 2)
            t_tag = font_xs.render(active_rev["tag"], True, (255, 255, 255))
            screen.blit(t_tag, (bx + SQ_SIZE - 13 - t_tag.get_width() // 2, by + 13 - t_tag.get_height() // 2))

        if self.review_mode and active_rev and active_rev["best"]:
            self.draw_arrow(active_rev["best"].from_square, active_rev["best"].to_square, (129, 182, 76))

        self.draw_player_bar(BOARD_Y + BOARD_SIZE + 12, bot_name, is_w_bottom, self.w_time if is_w_bottom else self.b_time, disp_board.turn == self.player_color, b_lost if is_w_bottom else w_lost, diff if is_w_bottom else -diff)
        self._draw_side_panel(disp_board, active_rev)

        if disp_board.is_check() and not is_mate and not self.review_mode and pygame.time.get_ticks() < self.check_banner_until:
            chk_box = pygame.Rect(BOARD_X + BOARD_SIZE // 2 - 110, BOARD_Y + 18, 220, 50)
            pygame.draw.rect(screen, (40, 36, 20), chk_box, border_radius=12)
            pygame.draw.rect(screen, (255, 205, 0), chk_box, 3, border_radius=12)
            chk_txt = font_lg.render("ШАХ!", True, (255, 220, 40))
            screen.blit(chk_txt, (chk_box.centerx - chk_txt.get_width() // 2, chk_box.centery - chk_txt.get_height() // 2))

        if self.promo_move:
            box = pygame.Rect(BOARD_X + BOARD_SIZE // 2 - 170, BOARD_Y + 230, 340, 102)
            pygame.draw.rect(screen, (32, 30, 28), box, border_radius=12)
            pygame.draw.rect(screen, (129, 182, 76), box, 2, border_radius=12)
            for idx, sym in enumerate(['Q', 'R', 'B', 'N']):
                draw_piece_graphic(screen, sym if self.board.turn == chess.WHITE else sym.lower(), box.x + 16 + idx * 78, box.y + 14, 72)

        big_title = "МАТ!" if is_mate else ("ПАТ!" if self.board.is_stalemate() else ("ВРЕМЯ ВЫШЛО" if self.timeout_winner else None))
        sub_title = ("Чёрные победили!" if self.board.turn == chess.WHITE else "Белые победили!") if is_mate else ("Ничья" if self.board.is_stalemate() else self.timeout_winner)

        if big_title and not self.review_mode:
            overlay = pygame.Surface((BOARD_SIZE, BOARD_SIZE), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 130))
            screen.blit(overlay, (BOARD_X, BOARD_Y))
            card = pygame.Rect(BOARD_X + 20, BOARD_Y + 115, BOARD_SIZE - 40, 310)
            pygame.draw.rect(screen, (36, 34, 31), card, border_radius=16)
            pygame.draw.rect(screen, (235, 65, 65) if is_mate else (129, 182, 76), card, 3, border_radius=16)
            t_big = font_xl.render(big_title, True, (255, 85, 85) if is_mate else (255, 220, 80))
            t_sub = font_md.render(sub_title, True, (245, 245, 245))
            screen.blit(t_big, (card.centerx - t_big.get_width() // 2, card.y + 16))
            screen.blit(t_sub, (card.centerx - t_sub.get_width() // 2, card.y + 66))
            acc_s = font_sm.render(f"Точность:   Белые {self.calc_accuracy(chess.WHITE)}%   |   Чёрные {self.calc_accuracy(chess.BLACK)}%", True, (180, 225, 130))
            screen.blit(acc_s, (card.centerx - acc_s.get_width() // 2, card.y + 102))
            for idx, (tg, lbl) in enumerate([("!!", "Блестяще"), ("★", "Лучший"), ("✓", "Хорошо"), ("?!", "Неточн."), ("?", "Ошибка"), ("??", "Зевок")]):
                cnt = sum(1 for r in self.move_reviews if r["tag"] == tg)
                screen.blit(font_sm.render(f"{tg}  {lbl}:  {cnt}", True, (230, 230, 230)), (card.x + 42 + (idx // 3) * 235, card.y + 135 + (idx % 3) * 32))
            if self.move_reviews:
                self.btn_review.draw(screen, True)
            if self.lobby.mode != "ONLINE":
                self.btn_rematch.draw(screen)

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
            toggle_fullscreen()
            return
        if event.type == pygame.MOUSEBUTTONDOWN:
            event = pygame.event.Event(event.type, button=event.button, pos=map_mouse_pos(event.pos))
        if self.state == "LOBBY":
            res = self.lobby.handle_event(event)
            if res == "START":
                self.start_game()
            elif res == "ERR_CODE":
                self.error_msg = "Код должен состоять из 5 цифр!"
            return
        if event.type == pygame.KEYDOWN and self.review_mode and self.move_reviews:
            if event.key == pygame.K_LEFT and self.review_step > 0:
                self.review_step -= 1
            elif event.key == pygame.K_RIGHT and self.review_step < len(self.move_reviews) - 1:
                self.review_step += 1
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            if self.promo_move:
                bx = BOARD_X + BOARD_SIZE // 2 - 170
                if BOARD_Y + 240 <= pos[1] <= BOARD_Y + 320 and bx + 16 <= pos[0] <= bx + 328:
                    pt = [chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT][min(3, max(0, (pos[0] - (bx + 16)) // 78))]
                    m = chess.Move(self.promo_move.from_square, self.promo_move.to_square, promotion=pt)
                    self.promo_move = None
                    self.execute_move(m)
                return
            if self.btn_top_menu.clicked(pos):
                self.close_cloud()
                self.state = "LOBBY"
                return
            if self.state == "PLAYING":
                if self.btn_top_theme.clicked(pos):
                    self.lobby.theme_idx = (self.lobby.theme_idx + 1) % len(self.lobby.get_available_themes())
                    return
                if self.btn_top_sound.clicked(pos):
                    self.sound_on = not self.sound_on
                    return
                if self.btn_top_hint.clicked(pos):
                    self.request_hint()
                    return
                if self.move_reviews and self.btn_toggle_review.clicked(pos):
                    self.review_mode = not self.review_mode
                    if self.review_mode:
                        self.review_step = len(self.move_reviews) - 1
                    return
                if self.review_mode:
                    if self.btn_rev_prev.clicked(pos) and self.review_step > 0:
                        self.review_step -= 1
                    elif self.btn_rev_next.clicked(pos) and self.review_step < len(self.move_reviews) - 1:
                        self.review_step += 1
                    return
                if (self.board.is_game_over() or self.timeout_winner) and self.move_reviews and self.btn_review.clicked(pos):
                    self.review_mode = True
                    self.review_step = 0
                    return
                if self.lobby.mode != "ONLINE" and (self.btn_top_restart.clicked(pos) or ((self.board.is_game_over() or self.timeout_winner) and self.btn_rematch.clicked(pos))):
                    self.start_game()
                    return
                if self.animating or self.board.is_game_over() or self.timeout_winner:
                    return
                if self.lobby.mode in ("ONLINE", "BOT") and self.board.turn != self.player_color:
                    return
                sq = self.coords_to_sq(*pos)
                if sq is None:
                    return
                for m in self.valid_moves:
                    if m.to_square == sq:
                        if m.promotion:
                            self.promo_move = m
                        else:
                            self.execute_move(m)
                        return
                p = self.board.piece_at(sq)
                if p and p.color == self.board.turn:
                    self.selected_sq = sq
                    self.valid_moves = [m for m in self.board.legal_moves if m.from_square == sq and (m.promotion is None or m.promotion == chess.QUEEN)]
                else:
                    self.selected_sq = None
                    self.valid_moves = []

def main():
    app = ChessApp()
    while True:
        clock.tick(FPS)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                app.close_cloud()
                pygame.quit()
                sys.exit()
            app.handle_event(event)
        app.update()
        if app.state == "LOBBY":
            app.lobby.draw(screen, app.error_msg)
        else:
            app.draw_game()
        if pygame.time.get_ticks() < app.update_toast_until:
            toast = pygame.Rect(WIDTH - 345, HEIGHT - 58, 320, 42)
            pygame.draw.rect(screen, (38, 115, 62), toast, border_radius=10)
            pygame.draw.rect(screen, (145, 225, 115), toast, 2, border_radius=10)
            t_msg = font_sm.render("Установлена новая версия игры!", True, (255, 255, 255))
            screen.blit(t_msg, (toast.centerx - t_msg.get_width() // 2, toast.centery - t_msg.get_height() // 2))
        display_surf.fill((20, 19, 18))
        rect, _ = get_scale_rect()
        display_surf.blit(pygame.transform.smoothscale(screen, (rect.width, rect.height)), rect.topleft)
        pygame.display.flip()

if __name__ == "__main__":
    main()
