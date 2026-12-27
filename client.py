import pygame
import chess
import threading
import sys
import uuid
import os
import math
import paho.mqtt.client as mqtt
from graphics import THEMES, Button, draw_piece_graphic
from bot import get_best_bot_move, classify_move
from lobby import LobbyMenu, TIME_OPTIONS
from sounds import SND_MOVE, SND_CAPTURE, SND_CHECK

WIDTH, HEIGHT = 700, 825
BOARD_SIZE = 640
BOARD_X = (WIDTH - BOARD_SIZE) // 2
BOARD_Y = 98
SQ_SIZE = BOARD_SIZE // 8
FPS = 60
BROKER = "broker.emqx.io"
VALS = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}

pygame.init()
display_surf = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
screen = pygame.Surface((WIDTH, HEIGHT))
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
    if is_fullscreen:
        display_surf = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
    else:
        display_surf = pygame.display.set_mode((WIDTH, HEIGHT))

class ChessApp:
    def __init__(self):
        self.state = "LOBBY"
        self.lobby = LobbyMenu(WIDTH, font_sm, font_md, font_lg)
        self.error_msg = ""
        self.my_id = str(uuid.uuid4())[:8]
        self.sound_on = True

        self.update_toast_until = 0
        flag_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "updated.flag")
        if os.path.exists(flag_path):
            try:
                os.remove(flag_path)
            except Exception:
                pass
            self.update_toast_until = pygame.time.get_ticks() + 5000

        self.btn_top_theme = Button(30, 8, 105, 32, "Доска", font_xs)
        self.btn_top_sound = Button(142, 8, 92, 32, "Звук: Вкл", font_xs)
        self.btn_top_hint = Button(241, 8, 95, 32, "Подсказка", font_xs, color=(55, 95, 145))
        self.btn_top_restart = Button(502, 8, 80, 32, "Заново", font_xs)
        self.btn_top_menu = Button(588, 8, 82, 32, "В меню", font_xs, color=(150, 55, 55))

        self.btn_review = Button(WIDTH // 2 - 215, BOARD_Y + 410, 205, 46, "Анализ с тренером", font_sm, color=(45, 125, 165))
        self.btn_rematch = Button(WIDTH // 2 + 10, BOARD_Y + 410, 205, 46, "Сыграть ещё раз", font_sm)
        self.btn_rev_prev = Button(BOARD_X + BOARD_SIZE - 215, BOARD_Y + BOARD_SIZE + 54, 100, 34, "< Назад", font_xs)
        self.btn_rev_next = Button(BOARD_X + BOARD_SIZE - 105, BOARD_Y + BOARD_SIZE + 54, 105, 34, "Вперёд >", font_xs)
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

    def apply_cheats(self):
        if self.lobby.mode == "ONLINE":
            return
        if "QUEEN" in self.lobby.active_cheats:
            for sq in range(8, 16):
                self.board.set_piece_at(sq, chess.Piece(chess.QUEEN, chess.WHITE))
        elif "KNIGHT" in self.lobby.active_cheats:
            for sq in range(8, 16):
                self.board.set_piece_at(sq, chess.Piece(chess.KNIGHT, chess.WHITE))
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

    def execute_move(self, move, send_net=True):
        board_before = self.board.copy()
        mover_color = self.board.turn
        is_cap = self.board.is_capture(move)
        is_castle = self.board.is_castling(move)

        self.animating = True
        self.anim_progress = 0.0
        self.anim_items = [(
            self.board.piece_at(move.from_square).symbol(),
            self.sq_to_coords(move.from_square),
            self.sq_to_coords(move.to_square),
            move.to_square
        )]

        if is_castle:
            rank = chess.square_rank(move.from_square)
            if chess.square_file(move.to_square) == 6:
                r_from, r_to = chess.square(7, rank), chess.square(5, rank)
            else:
                r_from, r_to = chess.square(0, rank), chess.square(3, rank)
            rook_sym = 'R' if mover_color == chess.WHITE else 'r'
            self.anim_items.append((rook_sym, self.sq_to_coords(r_from), self.sq_to_coords(r_to), r_to))

        self.board.push(move)
        self.last_move = move
        self.hint_move = None
        self.selected_sq = None
        self.valid_moves = []

        entry = {
            "move": move, "color": mover_color, "fen_after": self.board.fen(),
            "tag": "...", "name": "Оценка...", "badge_col": (120, 120, 120),
            "best": None, "comment": "Тренер анализирует позицию..."
        }
        self.move_reviews.append(entry)

        def analyze_worker():
            res = classify_move(board_before, move)
            entry["tag"] = res["tag"]
            entry["name"] = res["name"]
            entry["badge_col"] = res["color"]
            entry["best"] = res["best"]
            entry["comment"] = res["comment"]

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
        if self.lobby.mode == "ONLINE" and self.board.turn != self.player_color:
            return
        if self.lobby.mode == "BOT" and self.board.turn == chess.BLACK:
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
            wc = len(target_board.pieces(pt, chess.WHITE))
            bc = len(target_board.pieces(pt, chess.BLACK))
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
        p1 = (x1 + SQ_SIZE // 2, y1 + SQ_SIZE // 2)
        p2 = (x2 + SQ_SIZE // 2, y2 + SQ_SIZE // 2)
        pygame.draw.line(screen, color, p1, p2, 8)
        angle = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
        head = 20
        left = (p2[0] - head * math.cos(angle - 0.45), p2[1] - head * math.sin(angle - 0.45))
        right = (p2[0] - head * math.cos(angle + 0.45), p2[1] - head * math.sin(angle + 0.45))
        pygame.draw.polygon(screen, color, [p2, left, right])

    def update(self):
        if self.state != "PLAYING":
            return
        now = pygame.time.get_ticks()
        dt, self.last_tick = (now - self.last_tick) / 1000.0, now

        if self.animating:
            speed = 0.27 if "FLASH" in self.lobby.active_cheats else 0.11
            self.anim_progress = min(1.0, self.anim_progress + speed)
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

            if self.lobby.mode == "BOT" and self.board.turn == chess.BLACK and not self.animating and not self.bot_thinking:
                self.bot_thinking = True
                def worker():
                    pygame.time.wait(220)
                    m = get_best_bot_move(self.board.copy(), self.lobby.bot_level)
                    if m and self.state == "PLAYING":
                        self.execute_move(m, send_net=False)
                    self.bot_thinking = False
                threading.Thread(target=worker, daemon=True).start()

    def draw_player_bar(self, y, name, is_white_side, time_sec, is_active, captured, adv):
        av_rect = pygame.Rect(BOARD_X, y, 40, 40)
        pygame.draw.rect(screen, (52, 50, 46), av_rect, border_radius=8)
        draw_piece_graphic(screen, "K" if is_white_side else "k", BOARD_X + 3, y + 3, 34)
        screen.blit(font_sm.render(name, True, (245, 245, 245)), (BOARD_X + 50, y + 1))

        for i, sym in enumerate(captured[:15]):
            draw_piece_graphic(screen, sym, BOARD_X + 48 + i * 16, y + 19, 22)
        if adv > 0:
            adv_x = BOARD_X + 52 + len(captured[:15]) * 16
            screen.blit(font_xs.render(f"+{adv}", True, (180, 178, 172)), (adv_x, y + 21))

        fmt = "∞" if not self.use_timer else f"{int(time_sec)//60:02d}:{int(time_sec)%60:02d}"
        clk_rect = pygame.Rect(BOARD_X + BOARD_SIZE - 115, y, 115, 40)
        bg_col = (129, 182, 76) if is_active else (44, 42, 39)
        txt_col = (255, 255, 255) if is_active else (165, 162, 156)
        pygame.draw.rect(screen, bg_col, clk_rect, border_radius=8)
        t_surf = font_md.render(fmt, True, txt_col)
        screen.blit(t_surf, (clk_rect.centerx - t_surf.get_width() // 2, clk_rect.centery - t_surf.get_height() // 2))

    def draw_game(self):
        screen.fill((34, 32, 30))
        if self.state == "WAITING":
            card = pygame.Rect(WIDTH // 2 - 220, HEIGHT // 2 - 80, 440, 150)
            pygame.draw.rect(screen, (44, 42, 39), card, border_radius=14)
            pygame.draw.rect(screen, (129, 182, 76), card, 2, border_radius=14)
            t1 = font_md.render(f"Комната #{self.lobby.room_code}", True, (255, 255, 255))
            t2 = font_sm.render("Ожидание подключения соперника...", True, (180, 178, 172))
            screen.blit(t1, (WIDTH // 2 - t1.get_width() // 2, card.y + 32))
            screen.blit(t2, (WIDTH // 2 - t2.get_width() // 2, card.y + 78))
            self.btn_top_menu.draw(screen)
            return

        active_rev = None
        if self.review_mode and self.move_reviews:
            active_rev = self.move_reviews[self.review_step]
            disp_board = chess.Board(active_rev["fen_after"])
            disp_move = active_rev["move"]
        else:
            disp_board = self.board
            disp_move = self.last_move
            if self.move_reviews:
                active_rev = self.move_reviews[-1]

        pygame.draw.rect(screen, (25, 24, 22), (0, 0, WIDTH, 48))
        pygame.draw.line(screen, (50, 48, 44), (0, 48), (WIDTH, 48), 1)

        self.btn_top_theme.draw(screen)
        self.btn_top_sound.text = "Звук: Вкл" if self.sound_on else "Звук: Выкл"
        self.btn_top_sound.draw(screen, self.sound_on)
        self.btn_top_hint.draw(screen, self.hint_move is not None)

        mode_lbl = f"Обзор: {self.review_step + 1}/{len(self.move_reviews)}" if self.review_mode else f"Ход #{disp_board.fullmove_number}"
        badge = pygame.Rect(344, 9, 150, 30)
        pygame.draw.rect(screen, (38, 36, 33), badge, border_radius=8)
        m_surf = font_xs.render(mode_lbl, True, (195, 192, 186))
        screen.blit(m_surf, (badge.centerx - m_surf.get_width() // 2, badge.centery - m_surf.get_height() // 2))

        if self.lobby.mode != "ONLINE":
            self.btn_top_restart.draw(screen)
        self.btn_top_menu.draw(screen)

        themes = self.lobby.get_available_themes()
        light_col, dark_col, high_col = THEMES[themes[self.lobby.theme_idx % len(themes)]]

        w_lost, b_lost, diff = self.get_captured(disp_board)
        is_w_bottom = (self.player_color == chess.WHITE)
        top_name = ("Бот (" + ["Новичок", "Любитель", "Мастер"][self.lobby.bot_level] + ")") if self.lobby.mode == "BOT" else ("Соперник" if self.lobby.mode == "ONLINE" else "Чёрные")
        bot_name = "Вы (Белые)" if is_w_bottom else ("Вы (Чёрные)" if self.lobby.mode == "ONLINE" else "Белые")

        self.draw_player_bar(53, top_name, not is_w_bottom, self.b_time if is_w_bottom else self.w_time,
                             not self.review_mode and disp_board.turn != self.player_color, w_lost if is_w_bottom else b_lost, -diff if is_w_bottom else diff)

        pygame.draw.rect(screen, (22, 21, 19), (BOARD_X - 4, BOARD_Y - 4, BOARD_SIZE + 8, BOARD_SIZE + 8), border_radius=6)

        files = "abcdefgh" if is_w_bottom else "hgfedcba"
        ranks = "87654321" if is_w_bottom else "12345678"
        for r in range(8):
            for c in range(8):
                il = (r + c) % 2 == 0
                col, tc = (light_col, dark_col) if il else (dark_col, light_col)
                x, y = BOARD_X + c * SQ_SIZE, BOARD_Y + r * SQ_SIZE
                pygame.draw.rect(screen, col, (x, y, SQ_SIZE, SQ_SIZE))
                if c == 0:
                    screen.blit(font_xs.render(ranks[r], True, tc), (x + 4, y + 3))
                if r == 7:
                    screen.blit(font_xs.render(files[c], True, tc), (x + SQ_SIZE - 13, y + SQ_SIZE - 19))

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
                    pygame.draw.circle(dot, (0, 0, 0, 65), (SQ_SIZE // 2, SQ_SIZE // 2), 11)
                    screen.blit(dot, (x, y))

        anim_targets = {item[3] for item in self.anim_items} if (self.animating and not self.review_mode) else set()
        for sq in chess.SQUARES:
            if sq in anim_targets:
                continue
            p = disp_board.piece_at(sq)
            if p:
                draw_piece_graphic(screen, p.symbol(), *self.sq_to_coords(sq), SQ_SIZE)

        if self.animating and not self.review_mode:
            t = 1 - (1 - self.anim_progress) ** 3
            for sym, st_pos, en_pos, _ in self.anim_items:
                cx = st_pos[0] + (en_pos[0] - st_pos[0]) * t
                cy = st_pos[1] + (en_pos[1] - st_pos[1]) * t
                draw_piece_graphic(screen, sym, cx, cy, SQ_SIZE)

        if active_rev and disp_move and (not self.animating or self.review_mode):
            bx, by = self.sq_to_coords(disp_move.to_square)
            pygame.draw.circle(screen, active_rev["badge_col"], (bx + SQ_SIZE - 14, by + 14), 13)
            pygame.draw.circle(screen, (25, 24, 22), (bx + SQ_SIZE - 14, by + 14), 13, 2)
            t_tag = font_xs.render(active_rev["tag"], True, (255, 255, 255))
            screen.blit(t_tag, (bx + SQ_SIZE - 14 - t_tag.get_width() // 2, by + 14 - t_tag.get_height() // 2))

        if self.review_mode and active_rev and active_rev["best"]:
            self.draw_arrow(active_rev["best"].from_square, active_rev["best"].to_square, (129, 182, 76))

        if self.review_mode and active_rev:
            coach_box = pygame.Rect(BOARD_X, BOARD_Y + BOARD_SIZE + 8, BOARD_SIZE, 82)
            pygame.draw.rect(screen, (42, 40, 37), coach_box, border_radius=10)
            pygame.draw.rect(screen, active_rev["badge_col"], coach_box, 2, border_radius=10)
            title_c = font_sm.render(f"Тренер: {active_rev['name']}", True, active_rev["badge_col"])
            msg_c = font_xs.render(active_rev["comment"], True, (235, 235, 235))
            screen.blit(title_c, (coach_box.x + 14, coach_box.y + 10))
            screen.blit(msg_c, (coach_box.x + 14, coach_box.y + 34))
            self.btn_rev_prev.draw(screen, self.review_step > 0)
            self.btn_rev_next.draw(screen, self.review_step < len(self.move_reviews) - 1)
        else:
            self.draw_player_bar(BOARD_Y + BOARD_SIZE + 10, bot_name, is_w_bottom, self.w_time if is_w_bottom else self.b_time,
                                 disp_board.turn == self.player_color, b_lost if is_w_bottom else w_lost, diff if is_w_bottom else -diff)

        if disp_board.is_check() and not is_mate and not self.review_mode and pygame.time.get_ticks() < self.check_banner_until:
            chk_box = pygame.Rect(WIDTH // 2 - 120, BOARD_Y + 20, 240, 56)
            pygame.draw.rect(screen, (40, 36, 20), chk_box, border_radius=12)
            pygame.draw.rect(screen, (255, 205, 0), chk_box, 3, border_radius=12)
            chk_txt = font_lg.render("ШАХ!", True, (255, 220, 40))
            screen.blit(chk_txt, (chk_box.centerx - chk_txt.get_width() // 2, chk_box.centery - chk_txt.get_height() // 2))

        if self.promo_move:
            box = pygame.Rect(WIDTH // 2 - 180, BOARD_Y + 260, 360, 110)
            pygame.draw.rect(screen, (32, 30, 28), box, border_radius=12)
            pygame.draw.rect(screen, (129, 182, 76), box, 2, border_radius=12)
            for idx, sym in enumerate(['Q', 'R', 'B', 'N']):
                s_draw = sym if self.board.turn == chess.WHITE else sym.lower()
                draw_piece_graphic(screen, s_draw, box.x + 18 + idx * 82, box.y + 15, 76)

        big_title = None
        sub_title = self.timeout_winner
        if is_mate:
            big_title = "МАТ!"
            sub_title = "Чёрные победили!" if self.board.turn == chess.WHITE else "Белые победили!"
        elif self.board.is_stalemate():
            big_title = "ПАТ!"
            sub_title = "Ничья"
        elif self.timeout_winner:
            big_title = "ВРЕМЯ ВЫШЛО"

        if big_title and not self.review_mode:
            overlay = pygame.Surface((BOARD_SIZE, BOARD_SIZE), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 130))
            screen.blit(overlay, (BOARD_X, BOARD_Y))
            card = pygame.Rect(WIDTH // 2 - 230, BOARD_Y + 135, 460, 340)
            pygame.draw.rect(screen, (36, 34, 31), card, border_radius=16)
            pygame.draw.rect(screen, (235, 65, 65) if is_mate else (129, 182, 76), card, 3, border_radius=16)

            t_big = font_xl.render(big_title, True, (255, 85, 85) if is_mate else (255, 220, 80))
            t_sub = font_md.render(sub_title, True, (245, 245, 245))
            screen.blit(t_big, (WIDTH // 2 - t_big.get_width() // 2, card.y + 16))
            screen.blit(t_sub, (WIDTH // 2 - t_sub.get_width() // 2, card.y + 68))

            w_acc = self.calc_accuracy(chess.WHITE)
            b_acc = self.calc_accuracy(chess.BLACK)
            acc_s = font_sm.render(f"Точность:   Белые {w_acc}%   |   Чёрные {b_acc}%", True, (180, 225, 130))
            screen.blit(acc_s, (WIDTH // 2 - acc_s.get_width() // 2, card.y + 106))

            tags_info = [("!!", "Изумруд"), ("★", "Идеал"), ("✓", "Хорошо"), ("?!", "Неточн."), ("?", "Ошибка"), ("??", "Зевок")]
            for idx, (tg, lbl) in enumerate(tags_info):
                cnt = sum(1 for r in self.move_reviews if r["tag"] == tg)
                row_y = card.y + 140 + (idx % 3) * 36
                col_x = card.x + 35 + (idx // 3) * 215
                line_s = font_sm.render(f"{tg}  {lbl}:  {cnt}", True, (230, 230, 230))
                screen.blit(line_s, (col_x, row_y))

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

        if event.type == pygame.KEYDOWN and self.review_mode:
            if event.key == pygame.K_LEFT and self.review_step > 0:
                self.review_step -= 1
            elif event.key == pygame.K_RIGHT and self.review_step < len(self.move_reviews) - 1:
                self.review_step += 1

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            if self.promo_move:
                bx = WIDTH // 2 - 180
                if BOARD_Y + 275 <= pos[1] <= BOARD_Y + 355 and bx + 18 <= pos[0] <= bx + 346:
                    idx = (pos[0] - (bx + 18)) // 82
                    pt = [chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT][min(3, max(0, idx))]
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
                if self.review_mode:
                    if self.btn_rev_prev.clicked(pos) and self.review_step > 0:
                        self.review_step -= 1
                    elif self.btn_rev_next.clicked(pos) and self.review_step < len(self.move_reviews) - 1:
                        self.review_step += 1
                    return
                if (self.board.is_game_over() or self.timeout_winner) and self.move_reviews and self.btn_review.clicked(pos):
                if (self.board.is_game_over() or self.timeout_winner) and self.move_reviews and self.btn_review.clicked(pos):
                    self.review_mode = True
                    self.review_step = 0
                    return
                if self.lobby.mode != "ONLINE" and (self.btn_top_restart.clicked(pos) or ((self.board.is_game_over() or self.timeout_winner) and self.btn_rematch.clicked(pos))):
                    self.start_game()
                    return
                if self.animating or self.board.is_game_over() or self.timeout_winner:
                    return
                if (self.lobby.mode == "ONLINE" and self.board.turn != self.player_color) or (self.lobby.mode == "BOT" and self.board.turn == chess.BLACK):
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
                    self.valid_moves = [
                        m for m in self.board.legal_moves
                        if m.from_square == sq and (m.promotion is None or m.promotion == chess.QUEEN)
                    ]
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
            toast = pygame.Rect(WIDTH - 335, HEIGHT - 58, 315, 42)
            pygame.draw.rect(screen, (38, 115, 62), toast, border_radius=10)
            pygame.draw.rect(screen, (145, 225, 115), toast, 2, border_radius=10)
            t_msg = font_sm.render("Установлена новая версия игры!", True, (255, 255, 255))
            screen.blit(t_msg, (toast.centerx - t_msg.get_width() // 2, toast.centery - t_msg.get_height() // 2))

        display_surf.fill((20, 19, 18))
        rect, _ = get_scale_rect()
        scaled = pygame.transform.smoothscale(screen, (rect.width, rect.height))
        display_surf.blit(scaled, rect.topleft)
        pygame.display.flip()

if __name__ == "__main__":
    main()
