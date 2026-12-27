import pygame

THEMES = {
    "Chess.com": ((235, 236, 208), (119, 149, 86), (186, 202, 68)),
    "Классика": ((238, 216, 181), (181, 136, 99), (205, 210, 106)),
    "Океан": ((222, 227, 230), (140, 162, 173), (123, 183, 214)),
    "Кибер": ((48, 52, 68), (30, 33, 45), (0, 230, 160))
}
THEME_NAMES = list(THEMES.keys())

class Button:
    def __init__(self, x, y, w, h, text, font, color=(55, 52, 48), active_color=(129, 182, 76)):
        self.rect = pygame.Rect(x, y, w, h)
        self.text = text
        self.font = font
        self.color = color
        self.active_color = active_color

    def draw(self, surf, is_active=False):
        hover = self.rect.collidepoint(pygame.mouse.get_pos())
        col = self.active_color if is_active else self.color
        if hover and not is_active:
            col = (min(col[0] + 16, 255), min(col[1] + 16, 255), min(col[2] + 16, 255))
        pygame.draw.rect(surf, (22, 20, 18), self.rect.move(0, 3), border_radius=8)
        pygame.draw.rect(surf, col, self.rect, border_radius=8)
        border_col = (175, 225, 115) if is_active else (90, 86, 80)
        pygame.draw.rect(surf, border_col, self.rect, 2, border_radius=8)
        txt = self.font.render(self.text, True, (248, 248, 248))
        surf.blit(txt, (self.rect.centerx - txt.get_width() // 2, self.rect.centery - txt.get_height() // 2))

    def clicked(self, pos):
        return self.rect.collidepoint(pos)

def draw_piece_graphic(surface, piece_symbol, x, y, size):
    is_white = piece_symbol.isupper()
    p_type = piece_symbol.lower()

    # Новая палитра Staunton Neo (слоновая кость / обсидиан с золотистым отливом)
    main_col = (252, 249, 242) if is_white else (38, 40, 48)
    shade_col = (205, 196, 180) if is_white else (22, 24, 30)
    hi_col = (255, 255, 255) if is_white else (95, 102, 120)
    line_col = (35, 32, 28) if is_white else (225, 228, 238)
    accent_col = (180, 155, 110) if is_white else (130, 140, 165)

    cx, cy = x + size // 2, y + size // 2
    s = size * 0.43

    # Контактная тень под фигурой
    sh = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.ellipse(sh, (0, 0, 0, 65), (size * 0.16, size * 0.77, size * 0.68, size * 0.18))
    surface.blit(sh, (x, y))

    def poly(pts):
        pygame.draw.polygon(surface, main_col, pts)
        right = [p for p in pts if p[0] >= cx - 1]
        if len(right) >= 3:
            pygame.draw.polygon(surface, shade_col, right)
        pygame.draw.polygon(surface, line_col, pts, 2)

    def ring(y_off, w_mult):
        r = pygame.Rect(cx - s * w_mult, cy + s * y_off, s * w_mult * 2, max(4, int(s * 0.12)))
        pygame.draw.rect(surface, accent_col, r, border_radius=5)
        pygame.draw.rect(surface, line_col, r, 2, border_radius=5)

    # Массивный трехступенчатый цоколь
    poly([(cx - s*0.75, cy + s*0.84), (cx + s*0.75, cy + s*0.84), (cx + s*0.68, cy + s*0.68), (cx - s*0.68, cy + s*0.68)])
    poly([(cx - s*0.62, cy + s*0.68), (cx + s*0.62, cy + s*0.68), (cx + s*0.50, cy + s*0.52), (cx - s*0.50, cy + s*0.52)])
    ring(0.46, 0.52)

    if p_type == 'p':  # Пешка
        poly([(cx - s*0.44, cy + s*0.48), (cx + s*0.44, cy + s*0.48), (cx + s*0.22, cy - s*0.08), (cx - s*0.22, cy - s*0.08)])
        ring(-0.14, 0.34)
        rad = int(s * 0.33)
        pygame.draw.circle(surface, main_col, (cx, int(cy - s*0.38)), rad)
        pygame.draw.circle(surface, hi_col, (int(cx - rad*0.32), int(cy - s*0.38 - rad*0.32)), int(rad*0.32))
        pygame.draw.circle(surface, line_col, (cx, int(cy - s*0.38)), rad, 2)

    elif p_type == 'r':  # Ладья
        poly([(cx - s*0.48, cy + s*0.48), (cx + s*0.48, cy + s*0.48), (cx + s*0.36, cy - s*0.28), (cx - s*0.36, cy - s*0.28)])
        ring(-0.32, 0.45)
        poly([(cx - s*0.54, cy - s*0.32), (cx + s*0.54, cy - s*0.32), (cx + s*0.54, cy - s*0.70), (cx + s*0.30, cy - s*0.70),
              (cx + s*0.30, cy - s*0.50), (cx + s*0.12, cy - s*0.50), (cx + s*0.12, cy - s*0.70), (cx - s*0.12, cy - s*0.70),
              (cx - s*0.12, cy - s*0.50), (cx - s*0.30, cy - s*0.50), (cx - s*0.30, cy - s*0.70), (cx - s*0.54, cy - s*0.70)])
        # Бойница в центре башни
        pygame.draw.rect(surface, accent_col, (cx - s*0.08, cy - s*0.12, s*0.16, s*0.32), border_radius=3)

    elif p_type == 'n':  # Конь
        poly([(cx - s*0.48, cy + s*0.48), (cx + s*0.48, cy + s*0.48), (cx + s*0.44, cy + s*0.02),
              (cx + s*0.52, cy - s*0.38), (cx + s*0.28, cy - s*0.72), (cx + s*0.08, cy - s*0.86),
              (cx + s*0.02, cy - s*0.68), (cx - s*0.18, cy - s*0.68), (cx - s*0.60, cy - s*0.34),
              (cx - s*0.50, cy - s*0.12), (cx - s*0.14, cy - s*0.22), (cx - s*0.30, cy + s*0.18)])
        pygame.draw.line(surface, accent_col, (cx + s*0.24, cy - s*0.52), (cx + s*0.32, cy + s*0.20), 3)
        pygame.draw.circle(surface, line_col, (int(cx - s*0.26), int(cy - s*0.44)), 3)

    elif p_type == 'b':  # Слон
        poly([(cx - s*0.46, cy + s*0.48), (cx + s*0.46, cy + s*0.48), (cx + s*0.26, cy - s*0.08), (cx - s*0.26, cy - s*0.08)])
        ring(-0.14, 0.38)
        poly([(cx, cy - s*0.76), (cx + s*0.36, cy - s*0.34), (cx + s*0.22, cy - s*0.08), (cx - s*0.22, cy - s*0.08), (cx - s*0.36, cy - s*0.34)])
        pygame.draw.line(surface, line_col, (cx - s*0.08, cy - s*0.48), (cx + s*0.14, cy - s*0.26), 2)
        pygame.draw.circle(surface, accent_col, (cx, int(cy - s*0.84)), int(s*0.12))
        pygame.draw.circle(surface, line_col, (cx, int(cy - s*0.84)), int(s*0.12), 2)

    elif p_type == 'q':  # Ферзь
        poly([(cx - s*0.48, cy + s*0.48), (cx + s*0.48, cy + s*0.48), (cx + s*0.34, cy - s*0.04), (cx - s*0.34, cy - s*0.04)])
        ring(-0.08, 0.42)
        poly([(cx - s*0.34, cy - s*0.08), (cx + s*0.34, cy - s*0.08), (cx + s*0.62, cy - s*0.56),
              (cx + s*0.30, cy - s*0.26), (cx + s*0.18, cy - s*0.68), (cx, cy - s*0.28),
              (cx - s*0.18, cy - s*0.68), (cx - s*0.30, cy - s*0.26), (cx - s*0.62, cy - s*0.56)])
        for px, py in [(cx - s*0.62, cy - s*0.60), (cx - s*0.18, cy - s*0.72), (cx + s*0.18, cy - s*0.72), (cx + s*0.62, cy - s*0.60)]:
            pygame.draw.circle(surface, accent_col, (int(px), int(py)), int(s*0.09))
            pygame.draw.circle(surface, line_col, (int(px), int(py)), int(s*0.09), 2)

    elif p_type == 'k':  # Король
        poly([(cx - s*0.50, cy + s*0.48), (cx + s*0.50, cy + s*0.48), (cx + s*0.36, cy - s*0.08), (cx - s*0.36, cy - s*0.08)])
        ring(-0.12, 0.44)
        poly([(cx - s*0.36, cy - s*0.12), (cx + s*0.36, cy - s*0.12), (cx + s*0.46, cy - s*0.48), (cx, cy - s*0.60), (cx - s*0.46, cy - s*0.48)])
        pygame.draw.line(surface, accent_col, (cx, cy - s*0.60), (cx, cy - s*0.94), 5)
        pygame.draw.line(surface, accent_col, (cx - s*0.20, cy - s*0.78), (cx + s*0.20, cy - s*0.78), 5)
