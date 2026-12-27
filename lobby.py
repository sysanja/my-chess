import pygame
import random
from graphics import THEMES, THEME_NAMES, Button

TIME_OPTIONS = [0, 1, 3, 5, 10]
TABS = ["ИГРА", "НАСТРОЙКИ", "КОДЫ"]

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
        
        # Код комнаты (5 цифр) и роль в онлайне
        self.room_code = str(random.randint(10000, 99999))
        self.room_active = False
        self.online_role = "HOST"  # HOST (Белые) или JOIN (Черные)

        self.code_text = ""
        self.code_active = False
        self.code_status = ""
        self.active_cheats = set()

        self.top_tabs = [
            Button(40 + i * 190, 15, 180, 40, name, font_sm, color=(45, 50, 65), active_color=(70, 130, 180))
            for i, name in enumerate(TABS)
        ]

        self.btn_mode_bot = Button(80, 130, 150, 42, "Против Бота", font_sm)
        self.btn_mode_onl = Button(245, 130, 150, 42, "Онлайн (Код)", font_sm)
        self.btn_mode_loc = Button(410, 130, 150, 42, "На двоих (ПК)", font_sm)

        self.btn_bot_0 = Button(140, 205, 110, 38, "Легкий", font_sm)
        self.btn_bot_1 = Button(265, 205, 110, 38, "Средний", font_sm)
        self.btn_bot_2 = Button(390, 205, 110, 38, "Сложный", font_sm)

        self.btn_role_host = Button(80, 205, 175, 40, "Создать (Белые)", font_sm)
        self.btn_role_join = Button(265, 205, 175, 40, "Войти (Черные)", font_sm)
        self.room_rect = pygame.Rect(450, 205, 110, 40)

        self.time_btns = [
            Button(95 + i * 92, 165, 82, 40, "Без" if t == 0 else f"{t} мин", font_sm)
            for i, t in enumerate(TIME_OPTIONS)
        ]
        self.btn_theme = Button(170, 260, 300, 45, "", font_sm)

        self.code_rect = pygame.Rect(170, 175, 300, 44)
        self.btn_apply_code = Button(220, 235, 200, 40, "Активировать", font_sm, color=(65, 110, 160))
        self.btn_start = Button(170, 470, 300, 55, "НАЧАТЬ ИГРУ", font_md, color=(55, 145, 80))

    def get_available_themes(self):
        names = list(THEME_NAMES)
        if "VIP" in self.active_cheats:
            THEMES["Золото VIP"] = ((250, 235, 175), (185, 140, 45), (255, 215, 0))
            if "Золото VIP" not in names:
                names.append("Золото VIP")
        return names

    def apply_code(self):
        c = self.code_text.strip().upper()
        valid = {"QUEEN": "Армия ферзей!", "KNIGHT": "Армия коней!", "FLASH": "Супер-скорость!", "VIP": "Золотая доска VIP!"}
        if c in valid:
            if c in self.active_cheats:
                self.active_cheats.remove(c)
                self.code_status = f"Код {c} отключен"
            else:
                self.active_cheats.add(c)
                self.code_status = f"Активировано: {valid[c]}"
            self.code_text = ""
        else:
            self.code_status = "Неверный код! Попробуй: QUEEN, KNIGHT, FLASH, VIP"

    def draw(self, screen, error_msg):
        screen.fill((26, 28, 36))
        pygame.draw.rect(screen, (20, 22, 28), (0, 0, self.width, 70))

        for i, btn in enumerate(self.top_tabs):
            btn.draw(screen, self.active_tab == i)

        if self.active_tab == 0:
            title = self.font_lg.render("ВЫБОР РЕЖИМА", True, (240, 240, 245))
            screen.blit(title, (self.width // 2 - title.get_width() // 2, 85))
            self.btn_mode_bot.draw(screen, self.mode == "BOT")
            self.btn_mode_onl.draw(screen, self.mode == "ONLINE")
            self.btn_mode_loc.draw(screen, self.mode == "LOCAL")

            if self.mode == "BOT":
                self.btn_bot_0.draw(screen, self.bot_level == 0)
                self.btn_bot_1.draw(screen, self.bot_level == 1)
                self.btn_bot_2.draw(screen, self.bot_level == 2)
            elif self.mode == "ONLINE":
                self.btn_role_host.draw(screen, self.online_role == "HOST")
                self.btn_role_join.draw(screen, self.online_role == "JOIN")
                pygame.draw.rect(screen, (45, 48, 60), self.room_rect, border_radius=6)
                pygame.draw.rect(screen, (100, 200, 130) if self.room_active else (120, 120, 140), self.room_rect, 2, border_radius=6)
                code_s = self.font_md.render(self.room_code, True, (255, 255, 255))
                screen.blit(code_s, (self.room_rect.centerx - code_s.get_width() // 2, self.room_rect.y + 6))
                
                hint = self.font_sm.render("Код из 5 цифр (нажмите на поле справа, чтобы изменить)", True, (150, 160, 180))
                screen.blit(hint, (self.width // 2 - hint.get_width() // 2, 258))

            info = f"Время: {'Без лимита' if TIME_OPTIONS[self.time_idx] == 0 else str(TIME_OPTIONS[self.time_idx]) + ' мин'}  |  Доска: {self.get_available_themes()[self.theme_idx]}"
            inf_surf = self.font_sm.render(info, True, (170, 180, 200))
            screen.blit(inf_surf, (self.width // 2 - inf_surf.get_width() // 2, 315))

        elif self.active_tab == 1:
            lbl_t = self.font_md.render("Контроль времени (минут на игрока):", True, (230, 230, 240))
            screen.blit(lbl_t, (self.width // 2 - lbl_t.get_width() // 2, 115))
            for i, b in enumerate(self.time_btns):
                b.draw(screen, self.time_idx == i)

            themes = self.get_available_themes()
            self.theme_idx %= len(themes)
            self.btn_theme.text = f"Тема доски: {themes[self.theme_idx]}"
            self.btn_theme.draw(screen)

        elif self.active_tab == 2:
            lbl_c = self.font_md.render("Введите секретный код:", True, (230, 230, 240))
            screen.blit(lbl_c, (self.width // 2 - lbl_c.get_width() // 2, 125))
            pygame.draw.rect(screen, (45, 48, 60), self.code_rect, border_radius=6)
            pygame.draw.rect(screen, (100, 200, 130) if self.code_active else (120, 120, 140), self.code_rect, 2, border_radius=6)
            screen.blit(self.font_md.render(self.code_text, True, (255, 255, 255)), (self.code_rect.x + 12, self.code_rect.y + 8))

            self.btn_apply_code.draw(screen)
            if self.code_status:
                st = self.font_sm.render(self.code_status, True, (120, 230, 150))
                screen.blit(st, (self.width // 2 - st.get_width() // 2, 295))

            act_txt = "Активные коды: " + (", ".join(self.active_cheats) if self.active_cheats else "нет")
            act_s = self.font_sm.render(act_txt, True, (180, 185, 200))
            screen.blit(act_s, (self.width // 2 - act_s.get_width() // 2, 340))

        self.btn_start.draw(screen)
        if error_msg:
            err = self.font_sm.render(error_msg, True, (240, 90, 90))
            screen.blit(err, (self.width // 2 - err.get_width() // 2, 545))

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            self.room_active = self.room_rect.collidepoint(pos) and self.active_tab == 0 and self.mode == "ONLINE"
            self.code_active = self.code_rect.collidepoint(pos) and self.active_tab == 2

            for i, btn in enumerate(self.top_tabs):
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
                    if b.clicked(pos): self.time_idx = i
                if self.btn_theme.clicked(pos):
                    self.theme_idx = (self.theme_idx + 1) % len(self.get_available_themes())
            elif self.active_tab == 2:
                if self.btn_apply_code.clicked(pos):
                    self.apply_code()

            if self.btn_start.clicked(pos):
                if self.mode == "ONLINE" and len(self.room_code) != 5:
                    return "ERR_CODE"
                return "START"

        elif event.type == pygame.KEYDOWN:
            if self.room_active:
                if event.key == pygame.K_BACKSPACE: self.room_code = self.room_code[:-1]
                elif event.unicode.isdigit() and len(self.room_code) < 5:
                    self.room_code += event.unicode
            elif self.code_active:
                if event.key == pygame.K_RETURN: self.apply_code()
                elif event.key == pygame.K_BACKSPACE: self.code_text = self.code_text[:-1]
                elif event.unicode.isalnum() and len(self.code_text) < 12:
                    self.code_text += event.unicode.upper()
        return None

