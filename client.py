import pygame
import chess
import threading
import sys
import uuid
import os
import paho.mqtt.client as mqtt
from graphics import THEMES, Button, draw_piece_graphic
from bot import get_best_bot_move
from lobby import LobbyMenu, TIME_OPTIONS
from sounds import SND_MOVE, SND_CAPTURE, SND_CHECK

WIDTH, HEIGHT = 700, 810
BOARD_SIZE = 640
BOARD_X = (WIDTH - BOARD_SIZE) // 2
BOARD_Y = 95
SQ_SIZE = BOARD_SIZE // 8
FPS = 60
BROKER = "broker.emqx.io"
VALS = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Chess Pro")
clock = pygame.time.Clock()
font_xs = pygame.font.SysFont("segoeui", 14, bold=True)
font_sm = pygame.font.SysFont("segoeui", 16, bold=True)
font_md = pygame.font.SysFont("segoeui", 22, bold=True)
font_lg = pygame.font.SysFont("segoeui", 32, bold=True)

class ChessApp:
    def __init__(self):
        self.state = "LOBBY"
        self.lobby = LobbyMenu(WIDTH, font_sm, font_md, font_lg)
        self.error_msg = ""
        self.my_id = str(uuid.uuid4())[:8]

        self.update_toast_until = 0
        flag_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "updated.flag")
        if os.path.exists(flag_path):
            try:
                os.remove(flag_path)
            except Exception:
                pass
            self.update_toast_until = pygame.time.get_ticks() + 5000

        self.btn_top_theme = Button(30, 8, 110, 30, "🎨 Доска", font_xs)
        self.btn_top_restart = Button(148, 8, 100, 30, "↻ Заново", font_xs)
        self.btn_top_menu = Button(WIDTH - 115, 8, 85, 30, "В меню", font_xs, color=(145, 55, 55))
        self.btn_rematch = Button(WIDTH // 2 - 110, BOARD_Y + 345, 220, 46, "Сыграть ещё раз", font_sm)
        self.reset_game_vars()

    def reset_game_vars(self):
        self.board = chess.Board()
        self.selected_sq = None
        self.valid_moves = []
        self.last_move = None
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
        self.anim_piece = None
        self.anim_start_pos = self.anim_end_pos = (0, 0)
        self.anim_target_sq = None
        self.anim_progress = 0.0
        self.bot_thinking = False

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
        is_cap = self.board.is_capture(move)
        self.animating = True
        self.anim_piece = self.board.piece_at(move.from_square).symbol()
        self.anim_start_pos = self.sq_to_coords(move.from_square)
        self.anim_end_pos = self.sq_to_coords(move.to_square)
        self.anim_target_sq = move.to_square
        self.anim_progress = 0.0

        self.board.push(move)
        self.last_move = move
        self.selected_sq = None
        self.valid_moves = []

        if self.board.is_check():
            SND_CHECK.play()
        elif is_cap:
            SND_CAPTURE.play()
        else:
            SND_MOVE.play()

        if send_net and self.lobby.mode == "ONLINE":
            self.send_cloud(move.uci())

    def get_captured(self):
        start = {chess.PAWN: 8, chess.KNIGHT: 2, chess.BISHOP: 2, chess.ROOK: 2, chess.QUEEN: 1}
        w_lost, b_lost, w_score, b_score = [], [], 0, 0
        for pt, cnt in start.items():
            wc = len(self.board.pieces(pt, chess.WHITE))
            bc = len(self.board.pieces(pt, chess.BLACK))
            w_score += wc * VALS[pt]
            b_score += bc * VALS[pt]
            w_lost.extend([chess.Piece(pt, chess.WHITE).symbol()] * max(0, cnt - wc))
            b_lost.extend([chess.Piece(pt, chess.BLACK).symbol()] * max(0, cnt - bc))
        return w_lost, b_lost, w_score - b_score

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
        av_rect = pygame.Rect(BOARD_X, y, 38, 38)
        pygame.draw.rect(screen, (52, 50, 46), av_rect, border_radius=8)
        draw_piece_graphic(screen, "K" if is_white_side else "k", BOARD_X + 3, y + 3, 32)

        screen.blit(font_sm.render(name, True, (240, 240, 240)), (BOARD_X + 48, y + 1))

        for i, sym in enumerate(captured[:15]):
            draw_piece_graphic(screen, sym, BOARD_X + 46 + i * 16, y + 19, 20)
        if adv > 0:
            adv_x = BOARD_X + 48 + len(captured[:15]) * 16 + 4
            screen.blit(font_xs.render(f"+{adv}", True, (170, 168, 162)), (adv_x, y + 20))

        fmt = "∞" if not self.use_timer else f"{int(time_sec)//60:02d}:{int(time_sec)%60:02d}"
        clk_rect = pygame.Rect(BOARD_X + BOARD_SIZE - 115, y, 115, 38)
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
            t1 = font_md.render(f"Комната {self.lobby.room_code}", True, (255, 255, 255))
            t2 = font_sm.render("Ожидание подключения соперника...", True, (180, 178, 172))
            screen.blit(t1, (WIDTH // 2 - t1.get_width() // 2, card.y + 32))
            screen.blit(t2, (WIDTH // 2 - t2.get_width() // 2, card.y + 78))
            self.btn_top_menu.draw(screen)
            return

        pygame.draw.rect(screen, (26, 25, 23), (0, 0, WIDTH, 44))
        self.btn_top_theme.draw(screen)
        if self.lobby.mode != "ONLINE":
            self.btn_top_restart.draw(screen)
        self.btn_top_menu.draw(screen)

        themes = self.lobby.get_available_themes()
        light_col, dark_col, high_col = THEMES[themes[self.lobby.theme_idx % len(themes)]]

        w_lost, b_lost, diff = self.get_captured()
        is_w_bottom = (self.player_color == chess.WHITE)
        top_name = ("Бот (" + ["Новичок", "Любитель", "Мастер"][self.lobby.bot_level] + ")") if self.lobby.mode == "BOT" else ("Соперник" if self.lobby.mode == "ONLINE" else "Чёрные")
        bot_name = "Вы (Белые)" if is_w_bottom else ("Вы (Чёрные)" if self.lobby.mode == "ONLINE" else "Белые")

        self.draw_player_bar(50, top_name, not is_w_bottom, self.b_time if is_w_bottom else self.w_time,
                             self.board.turn != self.player_color, w_lost if is_w_bottom else b_lost, -diff if is_w_bottom else diff)
        self.draw_player_bar(BOARD_Y + BOARD_SIZE + 10, bot_name, is_w_bottom, self.w_time if is_w_bottom else self.b_time,
                             self.board.turn == self.player_color, b_lost if is_w_bottom else w_lost, diff if is_w_bottom else -diff)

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

        for sq in ([self.last_move.from_square, self.last_move.to_square] if self.last_move else []):
            s = pygame.Surface((SQ_SIZE, SQ_SIZE), pygame.SRCALPHA)
            s.fill((*high_col, 145))
            screen.blit(s, self.sq_to_coords(sq))

        if self.selected_sq is not None:
            s = pygame.Surface((SQ_SIZE, SQ_SIZE), pygame.SRCALPHA)
            s.fill((*high_col, 190))
            screen.blit(s, self.sq_to_coords(self.selected_sq))

        for m in self.valid_moves:
            x, y = self.sq_to_coords(m.to_square)
            if self.board.piece_at(m.to_square):
                pygame.draw.circle(screen, (205, 55, 55), (x + SQ_SIZE // 2, y + SQ_SIZE // 2), SQ_SIZE // 2 - 4, 4)
            else:
                dot = pygame.Surface((SQ_SIZE, SQ_SIZE), pygame.SRCALPHA)
                pygame.draw.circle(dot, (0, 0, 0, 65), (SQ_SIZE // 2, SQ_SIZE // 2), 11)
                screen.blit(dot, (x, y))

        for sq in chess.SQUARES:
            if self.animating and sq == self.anim_target_sq:
                continue
            p = self.board.piece_at(sq)
            if p:
                draw_piece_graphic(screen, p.symbol(), *self.sq_to_coords(sq), SQ_SIZE)

        if self.animating:
            t = 1 - (1 - self.anim_progress) ** 3
            cx = self.anim_start_pos[0] + (self.anim_end_pos[0] - self.anim_start_pos[0]) * t
            cy = self.anim_start_pos[1] + (self.anim_end_pos[1] - self.anim_start_pos[1]) * t
            draw_piece_graphic(screen, self.anim_piece, cx, cy, SQ_SIZE)

        if self.promo_move:
            box = pygame.Rect(WIDTH // 2 - 180, BOARD_Y + 260, 360, 110)
            pygame.draw.rect(screen, (32, 30, 28), box, border_radius=12)
            pygame.draw.rect(screen, (129, 182, 76), box, 2, border_radius=12)
            for idx, sym in enumerate(['Q', 'R', 'B', 'N']):
                s_draw = sym if self.board.turn == chess.WHITE else sym.lower()
                draw_piece_graphic(screen, s_draw, box.x + 18 + idx * 82, box.y + 15, 76)

        game_over_msg = self.timeout_winner
        if not game_over_msg:
            if self.board.is_checkmate():
                winner = "Чёрные победили!" if self.board.turn == chess.WHITE else "Белые победили!"
                game_over_msg = f"Мат • {winner}"
            elif self.board.is_stalemate():
                game_over_msg = "Ничья • Пат"

        if game_over_msg:
            overlay = pygame.Surface((BOARD_SIZE, BOARD_SIZE), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 110))
            screen.blit(overlay, (BOARD_X, BOARD_Y))
            card = pygame.Rect(WIDTH // 2 - 190, BOARD_Y + 230, 380, 180)
            pygame.draw.rect(screen, (36, 34, 31), card, border_radius=14)
            pygame.draw.rect(screen, (129, 182, 76), card, 2, border_radius=14)
            res_s = font_md.render(game_over_msg, True, (255, 255, 255))
            screen.blit(res_s, (WIDTH // 2 - res_s.get_width() // 2, card.y + 38))
            if self.lobby.mode != "ONLINE":
                self.btn_rematch.draw(screen, True)

    def handle_event(self, event):
        if self.state == "LOBBY":
            res = self.lobby.handle_event(event)
            if res == "START":
                self.start_game()
            elif res == "ERR_CODE":
                self.error_msg = "Код должен состоять из 5 цифр!"
            return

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
            t_msg = font_sm.render("✨ Установлена новая версия игры!", True, (255, 255, 255))
            screen.blit(t_msg, (toast.centerx - t_msg.get_width() // 2, toast.centery - t_msg.get_height() // 2))

        pygame.display.flip()

if __name__ == "__main__":
    main()
