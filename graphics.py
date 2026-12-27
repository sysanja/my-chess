import pygame

THEMES = {
    "Chess.com": ((235, 236, 208), (115, 149, 82), (245, 246, 130)),
    "Классика": ((240, 217, 181), (181, 136, 99), (205, 210, 106)),
    "Океан": ((222, 227, 230), (120, 152, 175), (123, 183, 214)),
    "Графит": ((68, 72, 82), (44, 47, 54), (95, 175, 130))
}
THEME_NAMES = list(THEMES.keys())
_PIECE_CACHE = {}

class Button:
    def __init__(self, x, y, w, h, text, font, color=(50, 48, 45), active_color=(129, 182, 76)):
        self.rect = pygame.Rect(x, y, w, h)
        self.text = text
        self.font = font
        self.color = color
        self.active_color = active_color

    def draw(self, surf, is_active=False):
        hover = self.rect.collidepoint(pygame.mouse.get_pos())
        col = self.active_color if is_active else self.color
        if hover and not is_active:
            col = (min(col[0] + 15, 255), min(col[1] + 15, 255), min(col[2] + 15, 255))
        pygame.draw.rect(surf, col, self.rect, border_radius=8)
        if is_active or hover:
            pygame.draw.rect(surf, (175, 225, 115) if is_active else (95, 92, 88), self.rect, 1, border_radius=8)
        txt = self.font.render(self.text, True, (245, 245, 245))
        surf.blit(txt, (self.rect.centerx - txt.get_width() // 2, self.rect.centery - txt.get_height() // 2))

    def clicked(self, pos):
        return self.rect.collidepoint(pos)

def draw_piece_graphic(surface, piece_symbol, x, y, size):
    key = (piece_symbol, size)
    if key not in _PIECE_CACHE:
        scale = 3
        big = size * scale
        surf = pygame.Surface((big, big), pygame.SRCALPHA)
        is_white = piece_symbol.isupper()
        p_type = piece_symbol.lower()

        fill = (252, 251, 248) if is_white else (46, 44, 42)
        outline = (42, 40, 38) if is_white else (22, 21, 20)
        detail = (60, 58, 55) if is_white else (220, 218, 215)
        lw = 5

        cx, cy = big // 2, big // 2
        s = big * 0.42

        # Мягкая тень под фигурой
        pygame.draw.ellipse(surf, (0, 0, 0, 48), (big * 0.18, big * 0.78, big * 0.64, big * 0.13))

        def poly(pts):
            pygame.draw.polygon(surf, fill, pts)
            pygame.draw.polygon(surf, outline, pts, lw)

        def band(y_off, w_mult, h_mult=0.10):
            r = pygame.Rect(cx - s * w_mult, cy + s * y_off, s * w_mult * 2, int(s * h_mult))
            pygame.draw.rect(surf, fill, r, border_radius=8)
            pygame.draw.rect(surf, outline, r, lw, border_radius=8)

        # Постамент
        poly([(cx - s*0.66, cy + s*0.80), (cx + s*0.66, cy + s*0.80), (cx + s*0.54, cy + s*0.58), (cx - s*0.54, cy + s*0.58)])
        band(0.51, 0.56, 0.09)

        if p_type == 'p':
            poly([(cx - s*0.40, cy + s*0.53), (cx + s*0.40, cy + s*0.53), (cx + s*0.20, cy - s*0.08), (cx - s*0.20, cy - s*0.08)])
            band(-0.13, 0.32, 0.09)
            rad = int(s * 0.30)
            pygame.draw.circle(surf, fill, (cx, int(cy - s*0.35)), rad)
            pygame.draw.circle(surf, outline, (cx, int(cy - s*0.35)), rad, lw)

        elif p_type == 'r':
            poly([(cx - s*0.43, cy + s*0.53), (cx + s*0.43, cy + s*0.53), (cx + s*0.33, cy - s*0.28), (cx - s*0.33, cy - s*0.28)])
            band(-0.32, 0.43, 0.09)
            poly([(cx - s*0.48, cy - s*0.32), (cx + s*0.48, cy - s*0.32), (cx + s*0.48, cy - s*0.66), (cx + s*0.26, cy - s*0.66),
                  (cx + s*0.26, cy - s*0.48), (cx + s*0.10, cy - s*0.48), (cx + s*0.10, cy - s*0.66), (cx - s*0.10, cy - s*0.66),
                  (cx - s*0.10, cy - s*0.48), (cx - s*0.26, cy - s*0.48), (cx - s*0.26, cy - s*0.66), (cx - s*0.48, cy - s*0.66)])

        elif p_type == 'n':
            poly([(cx - s*0.44, cy + s*0.53), (cx + s*0.44, cy + s*0.53), (cx + s*0.40, cy + s*0.02),
                  (cx + s*0.48, cy - s*0.36), (cx + s*0.24, cy - s*0.70), (cx + s*0.08, cy - s*0.84),
                  (cx + s*0.02, cy - s*0.66), (cx - s*0.18, cy - s*0.66), (cx - s*0.56, cy - s*0.32),
                  (cx - s*0.46, cy - s*0.12), (cx - s*0.14, cy - s*0.22), (cx - s*0.26, cy + s*0.18)])
            pygame.draw.line(surf, detail, (cx + s*0.22, cy - s*0.50), (cx + s*0.30, cy + s*0.20), 4)
            pygame.draw.circle(surf, detail, (int(cx - s*0.24), int(cy - s*0.42)), 5)

        elif p_type == 'b':
            poly([(cx - s*0.42, cy + s*0.53), (cx + s*0.42, cy + s*0.53), (cx + s*0.23, cy - s*0.06), (cx - s*0.23, cy - s*0.06)])
            band(-0.12, 0.35, 0.09)
            poly([(cx, cy - s*0.74), (cx + s*0.33, cy - s*0.32), (cx + s*0.21, cy - s*0.06), (cx - s*0.21, cy - s*0.06), (cx - s*0.33, cy - s*0.32)])
            pygame.draw.line(surf, detail, (cx - s*0.08, cy - s*0.46), (cx + s*0.12, cy - s*0.26), 4)
            pygame.draw.circle(surf, fill, (cx, int(cy - s*0.82)), int(s*0.10))
            pygame.draw.circle(surf, outline, (cx, int(cy - s*0.82)), int(s*0.10), lw)

        elif p_type == 'q':
            poly([(cx - s*0.44, cy + s*0.53), (cx + s*0.44, cy + s*0.53), (cx + s*0.31, cy - s*0.04), (cx - s*0.31, cy - s*0.04)])
            band(-0.08, 0.37, 0.09)
            poly([(cx - s*0.31, cy - s*0.08), (cx + s*0.31, cy - s*0.08), (cx + s*0.56, cy - s*0.54),
                  (cx + s*0.26, cy - s*0.26), (cx + s*0.15, cy - s*0.66), (cx, cy - s*0.28),
                  (cx - s*0.15, cy - s*0.66), (cx - s*0.26, cy - s*0.26), (cx - s*0.56, cy - s*0.54)])
            for px, py in [(cx - s*0.56, cy - s*0.58), (cx - s*0.15, cy - s*0.70), (cx + s*0.15, cy - s*0.70), (cx + s*0.56, cy - s*0.58)]:
                pygame.draw.circle(surf, fill, (int(px), int(py)), int(s*0.08))
                pygame.draw.circle(surf, outline, (int(px), int(py)), int(s*0.08), lw)

        elif p_type == 'k':
            poly([(cx - s*0.46, cy + s*0.53), (cx + s*0.46, cy + s*0.53), (cx + s*0.33, cy - s*0.06), (cx - s*0.33, cy - s*0.06)])
            band(-0.10, 0.39, 0.09)
            poly([(cx - s*0.33, cy - s*0.10), (cx + s*0.33, cy - s*0.10), (cx + s*0.43, cy - s*0.46), (cx, cy - s*0.58), (cx - s*0.43, cy - s*0.46)])
            pygame.draw.line(surf, detail, (cx, cy - s*0.58), (cx, cy - s*0.90), 6)
            pygame.draw.line(surf, detail, (cx - s*0.18, cy - s*0.76), (cx + s*0.18, cy - s*0.76), 6)

        _PIECE_CACHE[key] = pygame.transform.smoothscale(surf, (size, size))

    surface.blit(_PIECE_CACHE[key], (x, y))
