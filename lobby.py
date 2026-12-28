import pygame
import random
from graphics import THEMES, THEME_NAMES, draw_piece_graphic

TIME_OPTIONS = [0, 1, 3, 5, 10]
TABS = ["ИГРАТЬ", "ОФОРМЛЕНИЕ", "СЕКРЕТЫ"]

class ModernButton:
    def __init__(self, x, y, w, h, text, font, bg=(46, 44, 41), active_bg=(129, 182, 76), subtext="", subfont=None):
        self.rect = pygame.Rect(x, y, w, h)
        self.text = text
        self.subtext = subtext
        self.font = font
        self.subfont = subfont
        self.bg = bg
        self.active_bg = active_bg
        self.hover_anim = 0.0

    def draw(self, surf, active=False):
        hover = self.rect.collidepoint(pygame.mouse.get_pos())
        self.hover_anim += ((1.0 if hover else 0.0) - self.hover_anim) * 0.25
        base = self.active_bg if active else self.bg
        boost = int(16 * self.hover_anim) if not active else int(10 * self.hover_anim)
        col = (min(base[0] + boost, 255), min(base[1] + boost, 255), min(base[2] + boost, 255))
        draw_rect = self.rect.move(0, -1 if hover else 0)
        pygame.draw.rect(surf, (18, 17, 16), self.rect.move(0, 4), border_radius=12)
        pygame.draw.rect(surf, col, draw_rect, border_radius=12)
        border = (180, 230, 120) if active else ((115, 110, 102) if hover else (65, 62, 58))
        pygame.draw.rect(surf, border, draw_rect, 2, border_radius=12)
        txt = self.font.render(self.text, True, (255, 255, 255))
        if self.subtext and self.subfont:
            sub = self.subfont.render(self.subtext, True, (225, 235, 215) if active else (160, 156, 150))
            surf.blit(txt, (draw_rect.centerx - txt.get_width() // 2, draw_rect.y + 10))
            surf.blit(sub, (draw_rect.centerx - sub.get_width() // 2, draw_rect.y + 35))
        else:
            surf.blit(txt, (draw_rect.centerx - txt.get_width() // 2, draw_rect.centery - txt.get_height() // 2))

    def clicked(self, pos):
        return self.rect.collidepoint(pos)

class LobbyMenu:
    def __init__(self, width, height, font_xs, font_sm, font_md, font_lg):
        self.width = width
        self.height = height
        self.font_xs = font_xs
        self.font_sm = font_sm
        self.font_md = font_md
        self.font_lg = font_lg
        self.active_tab = 0
        self.mode = "BOT"
        self.bot_level = 1
        self.bot_side = "WHITE"
        self.time_idx = 3
        self.theme_idx = 0
        self.room_code = str(random.randint(10000, 99999))
        self.room_active = False
        self.online_role = "HOST"
        self.code_text = ""
        self.code_active = False
        self.code_status = ""
        self.active_cheats = set()

        self.left_panel = pygame.Rect(45, 35, 540, height - 70)
        self.card = pygame.Rect(615, 35, 620, height - 70)
        cx = self.card.x + 28
        cw = self.card.width - 56
        self.bg_cache = self._build_bg_cache()

        tab_w = (cw - 16) // 3
        self.tab_btns = [ModernButton(cx + i * (tab_w + 8), self.card.y + 105, tab_w, 42, name, font_sm, bg=(42, 40, 37), active_bg=(85, 130, 60)) for i, name in enumerate(TABS)]
        mode_w = (cw - 16) // 3
        self.btn_mode_bot = ModernButton(cx, self.card.y + 165, mode_w, 64, "Против ИИ", font_sm, subtext="Умный бот", subfont=font_xs)
        self.btn_mode_onl = ModernButton(cx + mode_w + 8, self.card.y + 165, mode_w, 64, "Онлайн", font_sm, subtext="По коду комнаты", subfont=font_xs)
        self.btn_mode_loc = ModernButton(cx + (mode_w + 8) * 2, self.card.y + 165, mode_w, 64, "На двоих", font_sm, subtext="За одним ПК", subfont=font_xs)

        b_w = (cw - 40) // 3
        self.btn_bot_0 = ModernButton(cx + 12, self.card.y + 252, b_w, 42, "Новичок", font_sm)
        self.btn_bot_1 = ModernButton(cx + 20 + b_w, self.card.y + 252, b_w, 42, "Любитель", font_sm)
        self.btn_bot_2 = ModernButton(cx + 28 + b_w * 2, self.card.y + 252, b_w, 42, "Мастер", font_sm)
        self.btn_side_w = ModernButton(cx + 12, self.card.y + 332, b_w, 38, "За Белых", font_xs)
        self.btn_side_r = ModernButton(cx + 20 + b_w, self.card.y + 332, b_w, 38, "Случайно", font_xs)
        self.btn_side_b = ModernButton(cx + 28 + b_w * 2, self.card.y + 332, b_w, 38, "За Чёрных", font_xs)

        self.btn_role_host = ModernButton(cx + 12, self.card.y + 262, 198, 48, "Создать (Белые)", font_sm)
        self.btn_role_join = ModernButton(cx + 218, self.card.y + 262, 198, 48, "Войти (Чёрные)", font_sm)
        self.room_rect = pygame.Rect(cx + 424, self.card.y + 262, cw - 436, 48)

        t_w = (cw - 32) // 5
        self.time_btns = [ModernButton(cx + i * (t_w + 8), self.card.y + 205, t_w, 46, "∞" if t == 0 else f"{t} мин", font_sm) for i, t in enumerate(TIME_OPTIONS)]
        self.btn_theme_prev = ModernButton(cx, self.card.y + 315, 64, 64, "<", font_md)
        self.btn_theme_next = ModernButton(cx + cw - 64, self.card.y + 315, 64, 64, ">", font_md)
        self.code_rect = pygame.Rect(self.card.centerx - 195, self.card.y + 225, 390, 52)
        self.btn_apply_code = ModernButton(self.card.centerx - 115, self.card.y + 295, 230, 46, "Активировать код", font_sm, bg=(70, 115, 165))
        self.btn_start = ModernButton(self.card.centerx - 200, self.card.bottom - 92, 400, 62, "▶  НАЧАТЬ ПАРТИЮ", font_md, bg=(129, 182, 76), active_bg=(145, 200, 88))
    def _build_bg_cache(self):
        surf = pygame.Surface((self.width, self.height)).convert()
        sq = 80
        for r in range(self.height // sq + 2):
            for c in range(self.width // sq + 2):
                col = (30, 28, 26) if (r + c) % 2 == 0 else (24, 23, 21)
                pygame.draw.rect(surf, col, (c * sq, r * sq, sq, sq))
        for p in (self.left_panel, self.card):
            pygame.draw.rect(surf, (16, 15, 14), p.move(0, 8), border_radius=20)
            pygame.draw.rect(surf, (35, 33, 30), p, border_radius=20)
            pygame.draw.rect(surf, (62, 59, 55), p, 2, border_radius=20)
        draw_piece_graphic(surf, "N", self.card.x + 150, self.card.y + 18, 58)
        surf.blit(self.font_lg.render("CHESS PRO", True, (250, 250, 250)), (self.card.x + 220, self.card.y + 18))
        surf.blit(self.font_sm.render("Онлайн  •  Умный ИИ  •  Тренер", True, (155, 152, 146)), (self.card.x + 222, self.card.y + 58))
        return surf

    def get_available_themes(self):
        names = list(THEME_NAMES)
        if "VIP" in self.active_cheats:
            THEMES["Золото VIP"] = ((250, 235, 175), (185, 140, 45), (255, 215, 0))
            if "Золото VIP" not in names: names.append("Золото VIP")
        return names

    def apply_code(self):
        c = self.code_text.strip().upper()
        valid = dict(QUEEN="Армия ферзей!", KNIGHT="Армия коней!", FLASH="Супер-скорость!", VIP="Золотая доска VIP!")
        if c in valid:
            if c in self.active_cheats:
                self.active_cheats.remove(c)
                self.code_status = f"Код {c} отключён"
            else:
                self.active_cheats.add(c)
                self.code_status = f"Активировано: {valid[c]}"
            self.code_text = ""
        else:
            self.code_status = "Доступные коды: QUEEN, KNIGHT, FLASH, VIP"

    def _draw_left_showcase(self, screen, theme_name):
        l_col, d_col, _ = THEMES[theme_name]
        b_size = 440
        sq = b_size // 8
        bx = self.left_panel.centerx - b_size // 2
        by = self.left_panel.y + 35
        pygame.draw.rect(screen, (22, 21, 19), (bx - 6, by - 6, b_size + 12, b_size + 12), border_radius=8)
        demo_rows = ["r.bqk..r", "pppp.ppp", "..n..n..", "..b.p...", "..B.P...", ".....N..", "PPPP.PPP", "RNBQK..R"]
        for r in range(8):
            for c in range(8):
                col = l_col if (r + c) % 2 == 0 else d_col
                x, y = bx + c * sq, by + r * sq
                pygame.draw.rect(screen, col, (x, y, sq, sq))
                ch = demo_rows[r][c]
                if ch != '.': draw_piece_graphic(screen, ch, x, y, sq)
        t_lbl = self.font_md.render(f"Тема доски: {theme_name}", True, (240, 238, 232))
        screen.blit(t_lbl, (self.left_panel.centerx - t_lbl.get_width() // 2, by + b_size + 26))
        tip = self.font_sm.render("F11 — переключить полноэкранный режим", True, (150, 148, 142))
        screen.blit(tip, (self.left_panel.centerx - tip.get_width() // 2, by + b_size + 64))

    def draw(self, screen, error_msg):
        screen.blit(self.bg_cache, (0, 0))
        themes = self.get_available_themes()
        self.theme_idx %= len(themes)
        cur_theme_name = themes[self.theme_idx]
        self._draw_left_showcase(screen, cur_theme_name)
        for i, btn in enumerate(self.tab_btns):
            btn.draw(screen, self.active_tab == i)
        cx = self.card.x + 28
        cw = self.card.width - 56

        if self.active_tab == 0:
            self.btn_mode_bot.draw(screen, self.mode == "BOT")
            self.btn_mode_onl.draw(screen, self.mode == "ONLINE")
            self.btn_mode_loc.draw(screen, self.mode == "LOCAL")
            panel = pygame.Rect(cx, self.card.y + 240, cw, 162)
            pygame.draw.rect(screen, (28, 27, 24), panel, border_radius=14)
            pygame.draw.rect(screen, (48, 46, 42), panel, 1, border_radius=14)
            if self.mode == "BOT":
                self.btn_bot_0.draw(screen, self.bot_level == 0)
                self.btn_bot_1.draw(screen, self.bot_level == 1)
                self.btn_bot_2.draw(screen, self.bot_level == 2)
                desc = ["Новичок: играет мягко и прощает ошибки", "Любитель: видит тактику на 2 хода вперёд", "Мастер: глубокий расчёт + позиционная игра"][self.bot_level]
                ds = self.font_xs.render(desc, True, (170, 168, 162))
                screen.blit(ds, (self.card.centerx - ds.get_width() // 2, self.card.y + 304))
                self.btn_side_w.draw(screen, self.bot_side == "WHITE")
                self.btn_side_r.draw(screen, self.bot_side == "RANDOM")
                self.btn_side_b.draw(screen, self.bot_side == "BLACK")
            elif self.mode == "ONLINE":
                self.btn_role_host.draw(screen, self.online_role == "HOST")
                self.btn_role_join.draw(screen, self.online_role == "JOIN")
                pygame.draw.rect(screen, (42, 40, 37), self.room_rect, border_radius=10)
                pygame.draw.rect(screen, (129, 182, 76) if self.room_active else (95, 92, 86), self.room_rect, 2, border_radius=10)
                cs = self.font_md.render(self.room_code, True, (255, 255, 255))
                screen.blit(cs, (self.room_rect.centerx - cs.get_width() // 2, self.room_rect.centery - cs.get_height() // 2))
                hint1 = self.font_sm.render("Нажмите на 5-значный код справа, чтобы ввести свой", True, (185, 182, 176))
                hint2 = self.font_xs.render("Передайте этот код другу для подключения к комнате", True, (140, 138, 132))
                screen.blit(hint1, (self.card.centerx - hint1.get_width() // 2, self.card.y + 328))
                screen.blit(hint2, (self.card.centerx - hint2.get_width() // 2, self.card.y + 358))
            else:
                loc_t = self.font_md.render("Классическая партия на одном экране", True, (235, 232, 226))
                loc_s = self.font_sm.render("Белые и чёрные ходят по очереди за одним ПК", True, (160, 156, 150))
                screen.blit(loc_t, (self.card.centerx - loc_t.get_width() // 2, self.card.y + 288))
                screen.blit(loc_s, (self.card.centerx - loc_s.get_width() // 2, self.card.y + 328))
            summary = pygame.Rect(cx, self.card.y + 416, cw, 118)
            pygame.draw.rect(screen, (28, 27, 24), summary, border_radius=14)
            pygame.draw.rect(screen, (48, 46, 42), summary, 1, border_radius=14)
            t_str = "Без лимита" if TIME_OPTIONS[self.time_idx] == 0 else f"{TIME_OPTIONS[self.time_idx]} минут на игрока"
            screen.blit(self.font_sm.render(f"⏱  Контроль времени:   {t_str}", True, (230, 228, 222)), (cx + 22, summary.y + 18))
            screen.blit(self.font_sm.render(f"🎨  Стиль доски:           {cur_theme_name}", True, (230, 228, 222)), (cx + 22, summary.y + 52))
            cheats_lbl = ", ".join(self.active_cheats) if self.active_cheats else "Стандартные правила"
            screen.blit(self.font_xs.render(f"✨  Модификаторы:        {cheats_lbl}", True, (165, 162, 156)), (cx + 22, summary.y + 84))

        elif self.active_tab == 1:
            screen.blit(self.font_md.render("Контроль времени", True, (240, 240, 240)), (cx, self.card.y + 168))
            for i, b in enumerate(self.time_btns): b.draw(screen, self.time_idx == i)
            screen.blit(self.font_md.render("Стиль шахматной доски", True, (240, 240, 240)), (cx, self.card.y + 276))
            self.btn_theme_prev.draw(screen)
            self.btn_theme_next.draw(screen)
            prev_box = pygame.Rect(cx + 80, self.card.y + 315, cw - 160, 64)
            pygame.draw.rect(screen, (28, 27, 24), prev_box, border_radius=12)
            t_title = self.font_md.render(cur_theme_name, True, (255, 255, 255))
            screen.blit(t_title, (prev_box.centerx - t_title.get_width() // 2, prev_box.centery - t_title.get_height() // 2))
            hint_theme = self.font_sm.render("Предпросмотр доски обновляется слева в реальном времени", True, (165, 162, 156))
            screen.blit(hint_theme, (self.card.centerx - hint_theme.get_width() // 2, self.card.y + 410))

        elif self.active_tab == 2:
            lbl_c = self.font_md.render("Активация секретных кодов", True, (240, 240, 240))
            screen.blit(lbl_c, (self.card.centerx - lbl_c.get_width() // 2, self.card.y + 180))
            pygame.draw.rect(screen, (45, 43, 39), self.code_rect, border_radius=12)
            pygame.draw.rect(screen, (129, 182, 76) if self.code_active else (95, 92, 86), self.code_rect, 2, border_radius=12)
            placeholder = self.code_text if self.code_text else "ВВЕДИТЕ КОД..."
            cs = self.font_md.render(placeholder, True, (255, 255, 255) if self.code_text else (120, 116, 110))
            screen.blit(cs, (self.code_rect.centerx - cs.get_width() // 2, self.code_rect.centery - cs.get_height() // 2))
            self.btn_apply_code.draw(screen)
            if self.code_status:
                st = self.font_sm.render(self.code_status, True, (145, 215, 95))
                screen.blit(st, (self.card.centerx - st.get_width() // 2, self.card.y + 365))
            act_s = self.font_sm.render("Активные эффекты: " + (", ".join(self.active_cheats) if self.active_cheats else "нет"), True, (180, 176, 170))
            screen.blit(act_s, (self.card.centerx - act_s.get_width() // 2, self.card.y + 415))

        self.btn_start.draw(screen, True)
        if error_msg:
            err = self.font_sm.render(error_msg, True, (245, 95, 95))
            screen.blit(err, (self.card.centerx - err.get_width() // 2, self.card.bottom - 24))

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            self.room_active = self.room_rect.collidepoint(pos) and self.active_tab == 0 and self.mode == "ONLINE"
            self.code_active = self.code_rect.collidepoint(pos) and self.active_tab == 2
            for i, btn in enumerate(self.tab_btns):
                if btn.clicked(pos): self.active_tab = i
            if self.active_tab == 0:
                if self.btn_mode_bot.clicked(pos): self.mode = "BOT"
                elif self.btn_mode_onl.clicked(pos): self.mode = "ONLINE"
                elif self.btn_mode_loc.clicked(pos): self.mode = "LOCAL"
                elif self.mode == "BOT":
                    if self.btn_bot_0.clicked(pos): self.bot_level = 0
                    elif self.btn_bot_1.clicked(pos): self.bot_level = 1
                    elif self.btn_bot_2.clicked(pos): self.bot_level = 2
                    elif self.btn_side_w.clicked(pos): self.bot_side = "WHITE"
                    elif self.btn_side_r.clicked(pos): self.bot_side = "RANDOM"
                    elif self.btn_side_b.clicked(pos): self.bot_side = "BLACK"
                elif self.mode == "ONLINE":
                    if self.btn_role_host.clicked(pos): self.online_role = "HOST"
                    elif self.btn_role_join.clicked(pos): self.online_role = "JOIN"
            elif self.active_tab == 1:
                for i, b in enumerate(self.time_btns):
                    if b.clicked(pos): self.time_idx = i
                total_themes = len(self.get_available_themes())
                if self.btn_theme_prev.clicked(pos): self.theme_idx = (self.theme_idx - 1) % total_themes
                elif self.btn_theme_next.clicked(pos): self.theme_idx = (self.theme_idx + 1) % total_themes
            elif self.active_tab == 2:
                if self.btn_apply_code.clicked(pos): self.apply_code()
            if self.btn_start.clicked(pos):
                return "ERR_CODE" if (self.mode == "ONLINE" and len(self.room_code) != 5) else "START"
        elif event.type == pygame.KEYDOWN:
            if self.room_active:
                if event.key == pygame.K_BACKSPACE: self.room_code = self.room_code[:-1]
                elif event.unicode.isdigit() and len(self.room_code) < 5: self.room_code += event.unicode
            elif self.code_active:
                if event.key == pygame.K_RETURN: self.apply_code()
                elif event.key == pygame.K_BACKSPACE: self.code_text = self.code_text[:-1]
                elif event.unicode.isalnum() and len(self.code_text) < 12: self.code_text += event.unicode.upper()
        return None
