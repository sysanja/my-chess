import pygame
import chess
import threading
import sys
import uuid
import paho.mqtt.client as mqtt
from graphics import THEMES, Button, draw_piece_graphic
from bot import get_best_bot_move
from lobby import LobbyMenu, TIME_OPTIONS
from sounds import SND_MOVE, SND_CAPTURE, SND_CHECK

WIDTH, HEIGHT = 640, 760
BOARD_SIZE = 640
TOP_BAR = 60
SQ_SIZE = BOARD_SIZE // 8
FPS = 60
BROKER = "broker.emqx.io"
VALS = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Chess.com Pygame")
clock = pygame.time.Clock()
font_sm = pygame.font.SysFont("segoeui", 17, bold=True)
font_md = pygame.font.SysFont("segoeui", 21, bold=True)
font_lg = pygame.font.SysFont("segoeui", 34, bold=True)

class ChessApp:
    def __init__(self):
        self.state = "LOBBY"
        self.lobby = LobbyMenu(WIDTH, font_sm, font_md, font_lg)
        self.error_msg = ""
        self.my_id = str(uuid.uuid4())[:8]

        self.btn_top_theme = Button(360, 12, 95, 36, "Доска", font_sm)
        self.btn_top_restart = Button(462, 12, 82, 36, "Заново", font_sm)
        self.btn_top_menu = Button(550, 12, 78, 36, "Лобби", font_sm, color=(155, 55, 55))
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
                self.error_msg = "Соперник вышел!"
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
            self.error_msg = "Нет сети!"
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
        return c * SQ_SIZE, TOP_BAR + r * SQ_SIZE

    def coords_to_sq(self, x, y):
        if y < TOP_BAR or y >= TOP_BAR + BOARD_SIZE:
            return None
        c, r = x // SQ_SIZE, (y - TOP_BAR) // SQ_SIZE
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
            speed = 0.27 if "FLASH" in self.lobby.active_cheats else 0.10
            self.anim_progress = min(1.0, self.anim_progress + speed)
            if self.anim_progress == 1.0:
                self.animating = False

        if not self.board.is_game_over() and not self.timeout_winner:
            if self.use_timer:
                if self.board.turn == chess.WHITE:
                    self.w_time = max(0.0, self.w_time - dt)
                    if self.w_time == 0:
                        self.timeout_winner = "Черные победили по времени!"
                else:
                    self.b_time = max(0.0, self.b_time - dt)
                    if self.b_time == 0:
                        self.timeout_winner = "Белые победили по времени!"

            if self.lobby.mode == "BOT" and self.board.turn == chess.BLACK and not self.animating and not self.bot_thinking:
                self.bot_thinking = True
                def worker():
                    pygame.time.wait(220)
                    m = get_best_bot_move(self.board.copy(), self.lobby.bot_level)
                    if m and self.state == "PLAYING":
                        self.execute_move(m, send_net=False)
                    self.bot_thinking = False
                threading.Thread(target=worker, daemon=True).start()
    def draw_game(self):
        screen.fill((38, 36, 33))
        if self.state == "WAITING":
            txt = font_md.render(f"Комната {self.lobby.room_code}: ожидание соперника...", True, (240, 240, 240))
            screen.blit(txt, (WIDTH // 2 - txt.get_width() // 2, HEIGHT // 2 - 20))
            self.btn_top_menu.draw(screen)
            return

        themes = self.lobby.get_available_themes()
        light_col, dark_col, high_col = THEMES[themes[self.lobby.theme_idx % len(themes)]]
        fmt = lambda s: "∞" if not self.use_timer else f"{int(s)//60:02d}:{int(s)%60:02d}"
        top_t = self.b_time if self.player_color == chess.WHITE else self.w_time
        bot_t = self.w_time if self.player_color == chess.WHITE else self.b_time
        is_my_turn = (self.board.turn == self.player_color) if self.lobby.mode != "LOCAL" else (self.board.turn == chess.WHITE)

        pygame.draw.rect(screen, (129, 182, 76) if not is_my_turn else (48, 46, 42), (12, 10, 145, 38), border_radius=6)
        screen.blit(font_md.render(fmt(top_t), True, (255, 255, 255)), (24, 15))
        pygame.draw.rect(screen, (129, 182, 76) if is_my_turn else (48, 46, 42), (12, TOP_BAR + BOARD_SIZE + 10, 145, 38), border_radius=6)
        screen.blit(font_md.render(fmt(bot_t), True, (255, 255, 255)), (24, TOP_BAR + BOARD_SIZE + 15))

        w_lost, b_lost, diff = self.get_captured()
        top_cap = w_lost if self.player_color == chess.WHITE else b_lost
        bot_cap = b_lost if self.player_color == chess.WHITE else w_lost
        for i, sym in enumerate(top_cap[:12]):
            draw_piece_graphic(screen, sym, 165 + i * 14, 14, 26)
        for i, sym in enumerate(bot_cap[:12]):
            draw_piece_graphic(screen, sym, 165 + i * 14, TOP_BAR + BOARD_SIZE + 14, 26)

        self.btn_top_theme.draw(screen)
        if self.lobby.mode != "ONLINE":
            self.btn_top_restart.draw(screen)
        self.btn_top_menu.draw(screen)

        files = "abcdefgh" if self.player_color == chess.WHITE else "hgfedcba"
        ranks = "87654321" if self.player_color == chess.WHITE else "12345678"
        cf = pygame.font.SysFont("segoeui", 13, bold=True)
        for r in range(8):
            for c in range(8):
                il = (r + c) % 2 == 0
                col, tc = (light_col, dark_col) if il else (dark_col, light_col)
                pygame.draw.rect(screen, col, (c * SQ_SIZE, TOP_BAR + r * SQ_SIZE, SQ_SIZE, SQ_SIZE))
                if c == 0:
                    screen.blit(cf.render(ranks[r], True, tc), (4, TOP_BAR + r * SQ_SIZE + 3))
                if r == 7:
                    screen.blit(cf.render(files[c], True, tc), (c * SQ_SIZE + SQ_SIZE - 12, TOP_BAR + BOARD_SIZE - 18))

        for sq in ([self.last_move.from_square, self.last_move.to_square] if self.last_move else []):
            s = pygame.Surface((SQ_SIZE, SQ_SIZE), pygame.SRCALPHA)
            s.fill((*high_col, 140))
            screen.blit(s, self.sq_to_coords(sq))

        if self.selected_sq is not None:
            s = pygame.Surface((SQ_SIZE, SQ_SIZE), pygame.SRCALPHA)
            s.fill((*high_col, 190))
            screen.blit(s, self.sq_to_coords(self.selected_sq))

        for m in self.valid_moves:
            x, y = self.sq_to_coords(m.to_square)
            if self.board.piece_at(m.to_square):
                pygame.draw.circle(screen, (210, 55, 55), (x + SQ_SIZE // 2, y + SQ_SIZE // 2), SQ_SIZE // 2 - 4, 4)
            else:
                dot = pygame.Surface((SQ_SIZE, SQ_SIZE), pygame.SRCALPHA)
                pygame.draw.circle(dot, (20, 20, 20, 75), (SQ_SIZE // 2, SQ_SIZE // 2), 11)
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
            pygame.draw.rect(screen, (30, 28, 26), (140, 310, 360, 110), border_radius=12)
            pygame.draw.rect(screen, (129, 182, 76), (140, 310, 360, 110), 2, border_radius=12)
            for idx, sym in enumerate(['Q', 'R', 'B', 'N']):
                s_draw = sym if self.board.turn == chess.WHITE else sym.lower()
                draw_piece_graphic(screen, s_draw, 160 + idx * 82, 325, 76)

        st = self.timeout_winner or ("МАТ!" if self.board.is_checkmate() else ("ПАТ!" if self.board.is_stalemate() else ("ШАХ!" if self.board.is_check() else "")))
        if st:
            st_s = font_md.render(st, True, (255, 210, 80))
            screen.blit(st_s, (WIDTH - st_s.get_width() - 15, TOP_BAR + BOARD_SIZE + 15))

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
                if 325 <= pos[1] <= 405 and 160 <= pos[0] <= 488:
                    idx = (pos[0] - 160) // 82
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
                if self.lobby.mode != "ONLINE" and self.btn_top_restart.clicked(pos):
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
                app.close_cloud()
                pygame.quit()
                sys.exit()
            app.handle_event(event)
        app.update()
        if app.state == "LOBBY":
            app.lobby.draw(screen, app.error_msg)
        else:
            app.draw_game()
        pygame.display.flip()

if __name__ == "__main__":
    main()

