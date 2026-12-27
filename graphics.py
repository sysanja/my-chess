import pygame
import math

THEMES = {
    "Классика": ((238, 216, 181), (181, 136, 99), (205, 210, 106)),
    "Изумруд": ((235, 236, 208), (119, 149, 86), (186, 202, 68)),
    "Океан": ((222, 227, 230), (140, 162, 173), (123, 183, 214)),
    "Кибер": ((48, 52, 68), (30, 33, 45), (0, 230, 160))
}
THEME_NAMES = list(THEMES.keys())

class Button:
    def __init__(self, x, y, w, h, text, font, color=(52, 58, 74), active_color=(62, 152, 92)):
        self.rect = pygame.Rect(x, y, w, h)
        self.text = text
        self.font = font
        self.color = color
        self.active_color = active_color

    def draw(self, surf, is_active=False):
        hover = self.rect.collidepoint(pygame.mouse.get_pos())
        col = self.active_color if is_active else self.color
        if hover and not is_active:
            col = (min(col[0] + 18, 255), min(col[1] + 18, 255), min(col[2] + 18, 255))

        # Тень кнопки
        shadow_rect = self.rect.move(0, 3)
        pygame.draw.rect(surf, (15, 17, 22), shadow_rect, border_radius=10)

        # Основа кнопки
        pygame.draw.rect(surf, col, self.rect, border_radius=10)
        border_col = (140, 230, 170) if is_active else ((140, 150, 175) if hover else (85, 92, 112))
        pygame.draw.rect(surf, border_col, self.rect, 2, border_radius=10)

        txt = self.font.render(self.text, True, (248, 249, 252))
        surf.blit(txt, (self.rect.centerx - txt.get_width() // 2, self.rect.centery - txt.get_height() // 2))

    def clicked(self, pos):
        return self.rect.collidepoint(pos)

def draw_piece_graphic(surface, piece_symbol, x, y, size):
    is_white = piece_symbol.isupper()
    p_type = piece_symbol.lower()

    # Палитра с объемом и бликами
    main_col = (248, 246, 240) if is_white else (42, 45, 54)
    shade_col = (212, 206, 194) if is_white else (26, 28, 35)
    hi_col = (255, 255, 255) if is_white else (82, 88, 104)
    line_col = (28, 30, 36) if is_white else (215, 220, 232)

    cx, cy = x + size // 2, y + size // 2
    s = size * 0.42

    # Мягкая двойная тень на доске
    sh = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.ellipse(sh, (0, 0, 0, 55), (size * 0.18, size * 0.76, size * 0.64, size * 0.18))
    pygame.draw.ellipse(sh, (0, 0, 0, 40), (size * 0.24, size * 0.79, size * 0.52, size * 0.12))
    surface.blit(sh, (x, y))

    def shape(pts, inner_offset=3):
        pygame.draw.polygon(surface, main_col, pts)
        # Внутренняя тень справа для объема
        if len(pts) >= 3:
            right_pts = [p for p in pts if p[0] >= cx - 2]
            if len(right_pts) >= 3:
                pygame.draw.polygon(surface, shade_col, right_pts)
        pygame.draw.polygon(surface, line_col, pts, 2)

    def collar(y_off, w_mult=0.45):
        rect = pygame.Rect(cx - s * w_mult, cy + s * y_off, s * w_mult * 2, s * 0.13)
        pygame.draw.rect(surface, main_col, rect, border_radius=4)
        pygame.draw.rect(surface, line_col, rect, 2, border_radius=4)

    # Многоступенчатый постамент (основание)
    shape([
        (cx - s * 0.72, cy + s * 0.82), (cx + s * 0.72, cy + s * 0.82),
        (cx + s * 0.65, cy + s * 0.66), (cx - s * 0.65, cy + s * 0.66)
    ])
    shape([
        (cx - s * 0.58, cy + s * 0.66), (cx + s * 0.58, cy + s * 0.66),
        (cx + s * 0.48, cy + s * 0.52), (cx - s * 0.48, cy + s * 0.52)
    ])

    if p_type == 'p':  # Пешка
        shape([
            (cx - s * 0.42, cy + s * 0.52), (cx + s * 0.42, cy + s * 0.52),
            (cx + s * 0.24, cy + s * 0.05), (cx + s * 0.16, cy - s * 0.12),
            (cx - s * 0.16, cy - s * 0.12), (cx - s * 0.24, cy + s * 0.05)
        ])
        collar(-0.14, 0.32)
        r = int(s * 0.31)
        pygame.draw.circle(surface, main_col, (cx, int(cy - s * 0.36)), r)
        pygame.draw.circle(surface, hi_col, (int(cx - r * 0.3), int(cy - s * 0.36 - r * 0.3)), int(r * 0.28))
        pygame.draw.circle(surface, line_col, (cx, int(cy - s * 0.36)), r, 2)

    elif p_type == 'r':  # Ладья
        shape([
            (cx - s * 0.46, cy + s * 0.52), (cx + s * 0.46, cy + s * 0.52),
            (cx + s * 0.34, cy - s * 0.28), (cx - s * 0.34, cy - s * 0.28)
        ])
        collar(-0.32, 0.44)
        shape([
            (cx - s * 0.50, cy - s * 0.32), (cx + s * 0.50, cy - s * 0.32),
            (cx + s * 0.50, cy - s * 0.66), (cx + s * 0.28, cy - s * 0.66),
            (cx + s * 0.28, cy - s * 0.48), (cx + s * 0.11, cy - s * 0.48),
            (cx + s * 0.11, cy - s * 0.66), (cx - s * 0.11, cy - s * 0.66),
            (cx - s * 0.11, cy - s * 0.48), (cx - s * 0.28, cy - s * 0.48),
            (cx - s * 0.28, cy - s * 0.66), (cx - s * 0.50, cy - s * 0.66)
        ])

    elif p_type == 'n':  # Конь (детализированный)
        shape([
            (cx - s * 0.46, cy + s * 0.52), (cx + s * 0.46, cy + s * 0.52),
            (cx + s * 0.40, cy + s * 0.05), (cx + s * 0.48, cy - s * 0.35),
            (cx + s * 0.26, cy - s * 0.68), (cx + s * 0.08, cy - s * 0.82),
            (cx + s * 0.02, cy - s * 0.66), (cx - s * 0.18, cy - s * 0.66),
            (cx - s * 0.56, cy - s * 0.34), (cx - s * 0.46, cy - s * 0.14),
            (cx - s * 0.14, cy - s * 0.22), (cx - s * 0.28, cy + s * 0.18)
        ])
        # Грива и глаз
        pygame.draw.line(surface, line_col, (cx + s * 0.22, cy - s * 0.48), (cx + s * 0.28, cy + s * 0.15), 2)
        pygame.draw.circle(surface, line_col, (int(cx - s * 0.24), int(cy - s * 0.42)), 3)

    elif p_type == 'b':  # Слон
        shape([
            (cx - s * 0.44, cy + s * 0.52), (cx + s * 0.44, cy + s * 0.52),
            (cx + s * 0.26, cy - s * 0.08), (cx - s * 0.26, cy - s * 0.08)
        ])
        collar(-0.12, 0.36)
        shape([
            (cx, cy - s * 0.72), (cx + s * 0.34, cy - s * 0.34),
            (cx + s * 0.22, cy - s * 0.08), (cx - s * 0.22, cy - s * 0.08),
            (cx - s * 0.34, cy - s * 0.34)
        ])
        # Прорезь на митре и шарик сверху
        pygame.draw.line(surface, line_col, (cx - s * 0.08, cy - s * 0.46), (cx + s * 0.12, cy - s * 0.28), 2)
        pygame.draw.circle(surface, main_col, (cx, int(cy - s * 0.80)), int(s * 0.11))
        pygame.draw.circle(surface, line_col, (cx, int(cy - s * 0.80)), int(s * 0.11), 2)

    elif p_type == 'q':  # Ферзь
        shape([
            (cx - s * 0.46, cy + s * 0.52), (cx + s * 0.46, cy + s * 0.52),
            (cx + s * 0.34, cy - s * 0.05), (cx - s * 0.34, cy - s * 0.05)
        ])
        collar(-0.08, 0.40)
        shape([
            (cx - s * 0.34, cy - s * 0.08), (cx + s * 0.34, cy - s * 0.08),
            (cx + s * 0.58, cy - s * 0.54), (cx + s * 0.28, cy - s * 0.26),
            (cx + s * 0.18, cy - s * 0.64), (cx, cy - s * 0.28),
            (cx - s * 0.18, cy - s * 0.64), (cx - s * 0.28, cy - s * 0.26),
            (cx - s * 0.58, cy - s * 0.54)
        ])
        for px, py in [(cx - s*0.58, cy - s*0.58), (cx - s*0.18, cy - s*0.68), (cx + s*0.18, cy - s*0.68), (cx + s*0.58, cy - s*0.58)]:
            pygame.draw.circle(surface, main_col, (int(px), int(py)), int(s * 0.08))
            pygame.draw.circle(surface, line_col, (int(px), int(py)), int(s * 0.08), 2)

    elif p_type == 'k':  # Король
        shape([
            (cx - s * 0.48, cy + s * 0.52), (cx + s * 0.48, cy + s * 0.52),
            (cx + s * 0.36, cy - s * 0.08), (cx - s * 0.36, cy - s * 0.08)
        ])
        collar(-0.12, 0.42)
        shape([
            (cx - s * 0.36, cy - s * 0.12), (cx + s * 0.36, cy - s * 0.12),
            (cx + s * 0.44, cy - s * 0.46), (cx, cy - s * 0.58),
            (cx - s * 0.44, cy - s * 0.46)
        ])
        pygame.draw.line(surface, line_col, (cx, cy - s * 0.58), (cx, cy - s * 0.90), 4)
        pygame.draw.line(surface, line_col, (cx - s * 0.18, cy - s * 0.76), (cx + s * 0.18, cy - s * 0.76), 4)
