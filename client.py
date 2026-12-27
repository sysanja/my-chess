import pygame
import random
from graphics import THEMES, THEME_NAMES, draw_piece_graphic

TIME_OPTIONS = [0, 1, 3, 5, 10]
TABS = ["ИГРАТЬ", "ОФОРМЛЕНИЕ", "СЕКРЕТЫ"]

class ModernButton:
    def __init__(self, x, y, w, h, text, font, bg=(46, 44, 41), active_bg=(129, 182, 76), subtext=""):
        self.rect = pygame.Rect(x, y, w, h)
        self.text = text
        self.subtext = subtext
        self.font = font
        self.bg = bg
        self.active_bg = active_bg

    def draw(self, surf, active=False):
        hover = self.rect.collidepoint(pygame.mouse.get_pos())
        col = self.active_bg if active else self.bg
        if hover and not active:
            col = (min(col[0] + 14, 255), min(col[1] + 14, 255), min(col[2] + 14, 255))

        pygame.draw.rect(surf, (20, 19, 18), self.rect.move(0, 4), border_radius=12)
        pygame.draw.rect(surf, col, self.rect, border_radius=12)
        border = (180, 230, 120) if active else ((110, 105, 98) if hover else (65, 62, 58))
        pygame.draw.rect(surf, border, self.rect, 2, border_radius=12)

        txt = self.font.render(self.text, True, (255, 255, 255))
        if self.subtext:
            sub_f = pygame.font.SysFont("segoeui", 13)
            sub = sub_f.render(self.subtext, True, (225, 235, 215) if active else (160, 156, 150))
            surf.blit(txt, (self.rect.centerx - txt.get_width() // 2, self.rect.y + 10))
            surf.blit(sub, (self.rect.centerx - sub.get_width() // 2, self.rect.y + 34))
        else:
            surf.blit(txt, (self.rect.centerx - txt.get_width() // 2, self.rect.centery - txt.get_height() // 2))

    def clicked(self, pos):
        return self.rect.collidepoint(pos)

class LobbyMenu:
    def __init__(self, width, font_sm, font_md, font_lg):
        self.width = width
        self.font_sm = font_sm
        self.font_md = font_md
        self.font_lg = font_lg

        self.active_tab = 0
        self.mode = "BOT"
        self.bot_level = 1
        self.time_idx = 3
        self.theme_idx = 0

        self.room_code = str(random.randint(10000, 99999))
        self.room_active = False
        self.online_role = "HOST"

        self.code_text = ""
        self.code_active = False
        self.code_status = ""
        self.active_cheats = set()

        # Верхние вкладки внутри карточки
        self.tab_btns = [
            ModernButton(65 + i * 172, 135, 166, 42, name, font_sm, bg=(42, 40, 37), active_bg=(85, 130, 60))
            for i, name in enumerate(TABS)
        ]

        # Карточки выбора режима
        self.btn_mode_bot = ModernButton(65, 200, 166, 62, "Против ИИ", font_sm, subtext="3 уровня бота")
        self.btn_mode_onl = ModernButton(237, 200, 166, 62, "Онлайн", font_sm, subtext="По коду комнаты")
        self.btn_mode_loc = ModernButton(409, 200, 166, 62, "На двоих", font_sm, subtext="За одним ПК")

        # Сложность бота
        self.btn_bot_0 = ModernButton(65, 285, 166, 44, "Новичок", font_sm)
        self.btn_bot_1 = ModernButton(237, 285, 166, 44, "Любитель", font_sm)
        self.btn_bot_2 = ModernButton(409, 285, 166, 44, "Мастер", font_sm)

        # Онлайн панель
        self.btn_role_host = ModernButton(65, 285, 185, 46, "Создать (Белые)", font_sm)
        self.btn_role_join = ModernButton(260, 285, 185, 46, "Войти (Чёрные)", font_sm)
        self.room_rect = pygame.Rect(455, 285, 120, 46)

        # Вкладка ОФОРМЛЕНИЕ и ВРЕМЯ
        self.time_btns = [
            ModernButton(65 + i * 103, 215, 96, 44, "∞" if t == 0 else f"{t} мин", font_sm)
            for i, t in enumerate(TIME_OPTIONS)
        ]
        self.btn_theme_prev = ModernButton(65, 315, 55, 55, "<", font_md)
        self.btn_theme_next = ModernButton(520, 315, 55, 55, ">", font_md)

        # Вкладка СЕКРЕТЫ
        self.code_rect = pygame.Rect(140, 235, 360, 50)
        self.btn_apply_code = ModernButton(210, 305, 220, 44, "Активировать код", font_sm, bg=(70, 115, 165))

        # Главная кнопка запуска
        self.btn_start = ModernButton(140, 560, 360, 64, "▶  НАЧАТЬ ПАРТИЮ", font_md, bg=(129, 182, 76), active_bg=(145, 200, 88))
    def get_available_themes(self):
        names = list(THEME_NAMES)
        if "VIP" in self.active_cheats:
            THEMES["Золото VIP"] = ((250, 235, 175), (185, 140, 45), (255, 215, 0))
            if "Золото VIP" not in names:
                names.append("Золото VIP")
        return names

    def apply_code(self):
        c = self.code_text.strip().upper()
        valid = {
            "QUEEN": "Армия ферзей!",
            "KNIGHT": "Армия коней!",
            "FLASH": "Супер-скорость!",
            "VIP": "Золотая доска VIP!"
        }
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

    def draw_background(self, screen):
        # Декоративная шахматная сетка на заднем плане
        sq = 80
        for r in range(10):
            for c in range(8):
                col = (34, 32, 30) if (r + c) % 2 == 0 else (26, 25, 23)
                pygame.draw.rect(screen, col, (c * sq, r * sq, sq, sq))

        # Центральная карточка меню
        card = pygame.Rect(40, 30, 560, 630)
        pygame.draw.rect(screen, (18, 17, 16), card.move(0, 6), border_radius=18)
        pygame.draw.rect(screen, (35, 33, 30), card, border_radius=18)
        pygame.draw.rect(screen, (62, 59, 55), card, 2, border_radius=18)

        # Логотип и заголовок
        draw_piece_graphic(screen, "N", 165, 42, 56)
        title = self.font_lg.render("CHESS PRO", True, (250, 250, 250))
        sub = self.font_sm.render("Онлайн  •  Бот  •  На двоих", True, (155, 152, 146))
        screen.blit(title, (230, 44))
        screen.blit(sub, (232, 82))

    def draw(self, screen, error_msg):
        self.draw_background(screen)

        for i, btn in enumerate(self.tab_btns):
            btn.draw(screen, self.active_tab == i)

        themes = self.get_available_themes()
        self.theme_idx %= len(themes)
        cur_theme_name = themes[self.theme_idx]

        if self.active_tab == 0:
            self.btn_mode_bot.draw(screen, self.mode == "BOT")
            self.btn_mode_onl.draw(screen, self.mode == "ONLINE")
            self.btn_mode_loc.draw(screen, self.mode == "LOCAL")

            # Блок настроек выбранного режима
            panel = pygame.Rect(65, 275, 510, 115)
            pygame.draw.rect(screen, (28, 27, 24), panel, border_radius=12)

            if self.mode == "BOT":
                self.btn_bot_0.draw(screen, self.bot_level == 0)
                self.btn_bot_1.draw(screen, self.bot_level == 1)
                self.btn_bot_2.draw(screen, self.bot_level == 2)
                desc = ["Случайные ходы — для тренировки", "Просчёт на 2 хода — сбалансированный соперник", "Глубокий анализ — для опытных игроков"][self.bot_level]
                ds = self.font_sm.render(desc, True, (170, 168, 162))
                screen.blit(ds, (self.width // 2 - ds.get_width() // 2, 348))

            elif self.mode == "ONLINE":
                self.btn_role_host.draw(screen, self.online_role == "HOST")
                self.btn_role_join.draw(screen, self.online_role == "JOIN")

                pygame.draw.rect(screen, (42, 40, 37), self.room_rect, border_radius=10)
                b_col = (129, 182, 76) if self.room_active else (95, 92, 86)
                pygame.draw.rect(screen, b_col, self.room_rect, 2, border_radius=10)
                cs = self.font_md.render(self.room_code, True, (255, 255, 255))
                screen.blit(cs, (self.room_rect.centerx - cs.get_width() // 2, self.room_rect.centery - cs.get_height() // 2))

                hint = self.font_sm.render("Кликните по 5-значному коду справа, чтобы ввести свой", True, (165, 162, 156))
                screen.blit(hint, (self.width // 2 - hint.get_width() // 2, 348))

            else:
                loc_t = self.font_md.render("Классическая партия на одном экране", True, (220, 218, 212))
                loc_s = self.font_sm.render("Белые и чёрные ходят по очереди", True, (155, 152, 146))
                screen.blit(loc_t, (self.width // 2 - loc_t.get_width() // 2, 300))
                screen.blit(loc_s, (self.width // 2 - loc_s.get_width() // 2, 338))

            # Нижняя сводка настроек + мини-превью доски
            summary = pygame.Rect(65, 410, 510, 125)
            pygame.draw.rect(screen, (28, 27, 24), summary, border_radius=12)

            t_str = "Без лимита" if TIME_OPTIONS[self.time_idx] == 0 else f"{TIME_OPTIONS[self.time_idx]} минут на игрока"
            screen.blit(self.font_sm.render(f"⏱  Время:  {t_str}", True, (225, 222, 216)), (90, 435))
            screen.blit(self.font_sm.render(f"🎨  Доска:  {cur_theme_name}", True, (225, 222, 216)), (90, 478))

            # Мини-доска 2x2 для превью стиля
            l_col, d_col, _ = THEMES[cur_theme_name]
            px, py = 465, 430
            for r in range(2):
                for c in range(2):
                    pygame.draw.rect(screen, l_col if (r + c) % 2 == 0 else d_col, (px + c * 42, py + r * 42, 42, 42))
            draw_piece_graphic(screen, "Q", px, py, 42)
            draw_piece_graphic(screen, "n", px + 42, py + 42, 42)

        elif self.active_tab == 1:
            lbl_t = self.font_md.render("Контроль времени", True, (240, 240, 240))
            screen.blit(lbl_t, (65, 185))
            for i, b in enumerate(self.time_btns):
                b.draw(screen, self.time_idx == i)

            lbl_d = self.font_md.render("Стиль шахматной доски", True, (240, 240, 240))
            screen.blit(lbl_d, (65, 280))
            self.btn_theme_prev.draw(screen)
            self.btn_theme_next.draw(screen)

            # Большое превью выбранной доски в центре
            l_col, d_col, _ = THEMES[cur_theme_name]
            prev_box = pygame.Rect(140, 315, 360, 190)
            pygame.draw.rect(screen, (28, 27, 24), prev_box, border_radius=12)
            t_title = self.font_md.render(cur_theme_name, True, (255, 255, 255))
            screen.blit(t_title, (self.width // 2 - t_title.get_width() // 2, 325))

            bx, by = 220, 365
            for r in range(2):
                for c in range(4):
                    pygame.draw.rect(screen, l_col if (r + c) % 2 == 0 else d_col, (bx + c * 50, by + r * 50, 50, 50))
            draw_piece_graphic(screen, "K", bx + 50, by, 50)
            draw_piece_graphic(screen, "q", bx + 100, by + 50, 50)

        elif self.active_tab == 2:
            lbl_c = self.font_md.render("Активация бонусных кодов", True, (240, 240, 240))
            screen.blit(lbl_c, (self.width // 2 - lbl_c.get_width() // 2, 195))

            pygame.draw.rect(screen, (45, 43, 39), self.code_rect, border_radius=10)
            b_col = (129, 182, 76) if self.code_active else (95, 92, 86)
            pygame.draw.rect(screen, b_col, self.code_rect, 2, border_radius=10)

            placeholder = self.code_text if self.code_text else "ВВЕДИТЕ КОД..."
            col_txt = (255, 255, 255) if self.code_text else (120, 116, 110)
            cs = self.font_md.render(placeholder, True, col_txt)
            screen.blit(cs, (self.code_rect.centerx - cs.get_width() // 2, self.code_rect.centery - cs.get_height() // 2))

            self.btn_apply_code.draw(screen)

            if self.code_status:
                st = self.font_sm.render(self.code_status, True, (145, 215, 95))
                screen.blit(st, (self.width // 2 - st.get_width() // 2, 370))

            act_txt = "Активные эффекты: " + (", ".join(self.active_cheats) if self.active_cheats else "нет")
            act_s = self.font_sm.render(act_txt, True, (180, 176, 170))
            screen.blit(act_s, (self.width // 2 - act_s.get_width() // 2, 420))

        self.btn_start.draw(screen, True)
        if error_msg:
            err = self.font_sm.render(error_msg, True, (245, 95, 95))
            screen.blit(err, (self.width // 2 - err.get_width() // 2, 632))

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            self.room_active = self.room_rect.collidepoint(pos) and self.active_tab == 0 and self.mode == "ONLINE"
            self.code_active = self.code_rect.collidepoint(pos) and self.active_tab == 2

            for i, btn in enumerate(self.tab_btns):
                if btn.clicked(pos):
                    self.active_tab = i

            if self.active_tab == 0:
                if self.btn_mode_bot.clicked(pos): self.mode = "BOT"
                elif self.btn_mode_onl.clicked(pos): self.mode = "ONLINE"
                elif self.btn_mode_loc.clicked(pos): self.mode = "LOCAL"
                elif self.mode == "BOT":
                    if self.btn_bot_0.clicked(pos): self.bot_level = 0
                    elif self.btn_bot_1.clicked(pos): self.bot_level = 1
                    elif self.btn_bot_2.clicked(pos): self.bot_level = 2
                elif self.mode == "ONLINE":
                    if self.btn_role_host.clicked(pos): self.online_role = "HOST"
                    elif self.btn_role_join.clicked(pos): self.online_role = "JOIN"

            elif self.active_tab == 1:
                for i, b in enumerate(self.time_btns):
                    if b.clicked(pos):
                        self.time_idx = i
                total_themes = len(self.get_available_themes())
                if self.btn_theme_prev.clicked(pos):
                    self.theme_idx = (self.theme_idx - 1) % total_themes
                elif self.btn_theme_next.clicked(pos):
                    self.theme_idx = (self.theme_idx + 1) % total_themes

            elif self.active_tab == 2:
                if self.btn_apply_code.clicked(pos):
                    self.apply_code()
            if self.btn_start.clicked(pos):
                return "ERR_CODE" if (self.mode == "ONLINE" and len(self.room_code) != 5) else "START"

        elif event.type == pygame.KEYDOWN:
            if self.room_active:
                if event.key == pygame.K_BACKSPACE:
                    self.room_code = self.room_code[:-1]
                elif event.unicode.isdigit() and len(self.room_code) < 5:
                    self.room_code += event.unicode
            elif self.code_active:
                if event.key == pygame.K_RETURN:
                    self.apply_code()
                elif event.key == pygame.K_BACKSPACE:
                    self.code_text = self.code_text[:-1]
                elif event.unicode.isalnum() and len(self.code_text) < 12:
                    self.code_text += event.unicode.upper()
        return None

